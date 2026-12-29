# Changes to pasta_curves 0.6.4

The original builds two tables for square roots at the first use, and keeps 77 kB on the
heap forever. On the device this was a quarter of the whole heap.

Here the compiler builds the same tables, and they are stored in flash. Nothing else is
changed, in particular no arithmetic. The tests `fp_sqrt_table_hash_is_perfect` and
`fq_sqrt_table_hash_is_perfect` compare the tables with those built by the original code.

`lazy_static` is no longer used, but still a dependency. Other Zcash crates rely on the
feature `spin_no_std`, which is enabled here.

Not included are the benchmarks, the book, and the scripts.

To see the changes, compare with the commit that added this folder. Drop this copy when
upstream has constant tables.
