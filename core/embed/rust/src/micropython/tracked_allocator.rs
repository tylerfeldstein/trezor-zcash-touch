use core::alloc::{GlobalAlloc, Layout};
use core::sync::atomic::{AtomicBool, AtomicUsize, Ordering};

use cty::c_void;
use sys::ulog;

use super::ffi;

pub struct TrackedAllocator;

static TOTAL: AtomicUsize = AtomicUsize::new(0);

static PEAK: AtomicUsize = AtomicUsize::new(0);

static ENABLE: AtomicBool = AtomicBool::new(false);

/// All heap allocations must happen within the `with_alloc` context.
/// Only single-threaded usage is supported.
pub fn with_alloc<F, R>(f: F) -> R
where
    F: FnOnce() -> R,
{
    ensure!(
        !ENABLE.swap(true, Ordering::Relaxed),
        "Allocator must be disabled"
    );
    ensure!(TOTAL.load(Ordering::Relaxed) == 0, "Leak detected");
    PEAK.store(0, Ordering::Relaxed);

    let result = f();

    ulog::debug!("Peak heap usage: {}", PEAK.load(Ordering::Relaxed));
    ensure!(
        ENABLE.swap(false, Ordering::Relaxed),
        "Allocator must be enabled"
    );
    // The result must not own heap memory, hence TOTAL should be zero.
    ensure!(TOTAL.load(Ordering::Relaxed) == 0, "Leak detected");

    result
}

unsafe impl GlobalAlloc for TrackedAllocator {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        #[cfg(feature = "zcash_shielded")]
        if permanent::is_active() {
            return permanent::alloc(layout);
        }

        ensure!(ENABLE.load(Ordering::Relaxed), "Disabled allocator");

        let size = layout.size();
        // SAFETY:
        //  - Unfortunately we cannot respect `layout.align()` as MicroPython GC does
        //    not support custom alignment.
        //  - `raw` is guaranteed to stay valid as long as `m_tracked_free()` is not
        //    called.
        // EXCEPTION:
        // - Terminates with a fatal error if allocation fails (better UX, instead of an
        //   internal Rust stdlib panic).
        let raw: *mut c_void = unsafe { ffi::m_tracked_calloc(1, size) };

        ensure!(!raw.is_null(), "Allocation failed");
        TOTAL.fetch_add(size, Ordering::Relaxed);
        PEAK.fetch_max(TOTAL.load(Ordering::Relaxed), Ordering::Relaxed);
        ensure!(raw.is_aligned_to(layout.align()), "Unaligned allocation");

        raw as _
    }
    unsafe fn dealloc(&self, ptr: *mut u8, _layout: Layout) {
        #[cfg(feature = "zcash_shielded")]
        if permanent::owns(ptr) {
            return permanent::dealloc(ptr, _layout.size());
        }

        ensure!(ENABLE.load(Ordering::Relaxed), "Disabled allocator");
        let raw = ptr as *mut c_void;
        TOTAL.fetch_sub(_layout.size(), Ordering::Relaxed);

        // SAFETY: We are the sole owner of the allocated value.
        unsafe { ffi::m_tracked_free(raw) };
    }

    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, new_size: usize) -> *mut u8 {
        #[cfg(feature = "zcash_shielded")]
        if permanent::resize(ptr, layout.size(), new_size) {
            return ptr;
        }

        // SAFETY: same as the default implementation. `new_size` is valid for the
        // alignment, this is a requirement of `realloc()`.
        unsafe {
            let new_layout = Layout::from_size_align_unchecked(new_size, layout.align());
            let new_ptr = self.alloc(new_layout);
            if !new_ptr.is_null() {
                core::ptr::copy_nonoverlapping(ptr, new_ptr, layout.size().min(new_size));
                self.dealloc(ptr, layout);
            }
            new_ptr
        }
    }
}

/// Memory for constant tables which a library builds on first use and keeps in
/// a `static`. They cannot live on the MicroPython heap, which does not outlive
/// a workflow.
#[cfg(feature = "zcash_shielded")]
pub mod permanent {
    use core::alloc::Layout;
    use core::cell::UnsafeCell;
    use core::ptr;
    use core::sync::atomic::{AtomicBool, AtomicUsize, Ordering};

    /// Two square root tables of the Pasta fields. Only the most recent
    /// allocation can be resized or freed, which leaves some waste.
    const ARENA_SIZE: usize = 80 * 1024;

    #[repr(align(16))]
    struct Arena(UnsafeCell<[u8; ARENA_SIZE]>);

    // SAFETY: only single-threaded usage is supported, and `alloc()` never hands
    // out overlapping parts.
    unsafe impl Sync for Arena {}

    static ARENA: Arena = Arena(UnsafeCell::new([0; ARENA_SIZE]));
    static USED: AtomicUsize = AtomicUsize::new(0);
    static ACTIVE: AtomicBool = AtomicBool::new(false);

    /// Allocations made by `f` are never freed. It must run only once per boot
    /// and must not handle secrets.
    pub fn with_permanent_alloc(f: impl FnOnce()) {
        ensure!(!ACTIVE.swap(true, Ordering::Relaxed), "Nested allocator");
        f();
        ACTIVE.store(false, Ordering::Relaxed);
        sys::ulog::debug!("Permanent heap usage: {}", USED.load(Ordering::Relaxed));
    }

    pub(super) fn is_active() -> bool {
        ACTIVE.load(Ordering::Relaxed)
    }

    pub(super) fn owns(ptr: *mut u8) -> bool {
        let start = ARENA.0.get() as usize;
        (start..start + ARENA_SIZE).contains(&(ptr as usize))
    }

    /// Resize the most recent allocation in place. Returns false if `ptr` is
    /// not that allocation, or if there is not enough space.
    pub(super) fn resize(ptr: *mut u8, old_size: usize, new_size: usize) -> bool {
        if !is_active() || !owns(ptr) {
            return false;
        }
        let start = ptr as usize - ARENA.0.get() as usize;
        if start + old_size != USED.load(Ordering::Relaxed) || new_size > ARENA_SIZE - start {
            return false;
        }
        USED.store(start + new_size, Ordering::Relaxed);
        true
    }

    pub(super) fn dealloc(ptr: *mut u8, size: usize) {
        // Anything but the most recent allocation is not reclaimed.
        resize(ptr, size, 0);
    }

    pub(super) fn alloc(layout: Layout) -> *mut u8 {
        let start = USED
            .load(Ordering::Relaxed)
            .next_multiple_of(layout.align());
        // A null pointer makes the caller fail with an allocation error.
        let Some(end) = start.checked_add(layout.size()) else {
            return ptr::null_mut();
        };
        if end > ARENA_SIZE || layout.align() > align_of::<Arena>() {
            return ptr::null_mut();
        }
        USED.store(end, Ordering::Relaxed);
        // SAFETY: `start` is within the arena.
        unsafe { ARENA.0.get().cast::<u8>().add(start) }
    }
}
