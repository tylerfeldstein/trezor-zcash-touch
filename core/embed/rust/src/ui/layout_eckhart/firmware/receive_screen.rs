use super::super::component::Button;
use super::super::constant::SCREEN;
use super::super::firmware::{theme, ActionBar, ActionBarMsg, Header, HeaderMsg};
use crate::strutil::TString;
use crate::ui::component::swipe_detect::SwipeConfig;
use crate::ui::component::{Component, Event, EventCtx, Pad, Qr};
use crate::ui::flow::Swipable;
use crate::ui::geometry::{Offset, Rect};
use crate::ui::shape::Renderer;
use crate::ui::util::Pager;

pub enum ReceiveMsg {
    /// Go back to the account list
    Close,
    /// Show the full address as text, so it can be compared character by
    /// character
    ShowAddress,
    /// Advance to the next receive address
    NextAddress,
}

/// Receive screen of the on-device wallet. It follows the dark theme; only the
/// QR code itself sits on a light card, because scanners expect dark modules on
/// a light background with a quiet zone.
pub struct ReceiveScreen {
    header: Header,
    qr: Qr,
    action_bar: ActionBar,
    allow_next: bool,
    background: Pad,
}

impl ReceiveScreen {
    pub fn new(title: TString<'static>, qr: Qr, allow_next: bool) -> Self {
        let action_bar = if allow_next {
            ActionBar::new_double(
                Button::with_icon(theme::ICON_INFO),
                Button::with_text("Next address".into()),
            )
        } else {
            ActionBar::new_single(Button::with_text("Show address".into()))
        };

        Self {
            header: Header::new(title).with_close_button(),
            qr: qr.with_card(),
            action_bar,
            allow_next,
            background: Pad::with_background(theme::BG),
        }
    }
}

impl Component for ReceiveScreen {
    type Msg = ReceiveMsg;

    fn place(&mut self, bounds: Rect) -> Rect {
        debug_assert_eq!(bounds.size(), SCREEN.size());

        let (rest, footer_area) = bounds.split_bottom(ActionBar::ACTION_BAR_HEIGHT);
        let (header_area, body_area) = rest.split_top(Header::HEADER_HEIGHT);

        // Largest centered square which fits between the header and the action bar
        let side = body_area
            .height()
            .min(body_area.inset(theme::SIDE_INSETS).width());
        let qr_area = Rect::from_center_and_size(body_area.center(), Offset::uniform(side));

        self.background.place(bounds);
        self.header.place(header_area);
        self.qr.place(qr_area);
        self.action_bar.place(footer_area);

        bounds
    }

    fn event(&mut self, ctx: &mut EventCtx, event: Event) -> Option<Self::Msg> {
        if let Some(HeaderMsg::Cancelled) = self.header.event(ctx, event) {
            return Some(ReceiveMsg::Close);
        }

        match self.action_bar.event(ctx, event) {
            Some(ActionBarMsg::Confirmed) if self.allow_next => Some(ReceiveMsg::NextAddress),
            Some(ActionBarMsg::Confirmed | ActionBarMsg::Cancelled) => {
                Some(ReceiveMsg::ShowAddress)
            }
            _ => None,
        }
    }

    fn render<'s>(&'s self, target: &mut impl Renderer<'s>) {
        self.background.render(target);
        self.header.render(target);
        self.qr.render(target);
        self.action_bar.render(target);
    }
}

#[cfg(feature = "micropython")]
impl Swipable for ReceiveScreen {
    fn get_swipe_config(&self) -> SwipeConfig {
        SwipeConfig::new()
    }

    fn get_pager(&self) -> Pager {
        Pager::single_page()
    }
}

#[cfg(feature = "ui_debug")]
impl crate::trace::Trace for ReceiveScreen {
    fn trace(&self, t: &mut dyn crate::trace::Tracer) {
        t.component("ReceiveScreen");
        t.child("header", &self.header);
        t.child("qr", &self.qr);
        t.child("action_bar", &self.action_bar);
    }
}
