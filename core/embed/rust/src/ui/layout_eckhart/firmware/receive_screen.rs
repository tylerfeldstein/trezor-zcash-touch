use super::super::component::{Button, ButtonMsg};
use super::super::constant::SCREEN;
use super::super::firmware::{theme, ActionBar, ActionBarMsg, Header};
use crate::strutil::TString;
use crate::ui::component::swipe_detect::SwipeConfig;
use crate::ui::component::{Component, Event, EventCtx, Label, Pad, Qr};
use crate::ui::flow::Swipable;
use crate::ui::geometry::{Alignment, Insets, Offset, Rect};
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

/// Receive screen of the on-device wallet: the QR code is the main content and
/// it is always drawn dark-on-light with a quiet zone, so any phone can scan
/// it.
pub struct ReceiveScreen {
    title: Label<'static>,
    close_button: Button,
    qr: Qr,
    action_bar: ActionBar,
    allow_next: bool,
    background: Pad,
    footer: Pad,
}

impl ReceiveScreen {
    const CLOSE_BUTTON_WIDTH: i16 = 80; // [px]
    const FOOTER_GAP: i16 = 6; // [px]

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
            title: Label::new(title, Alignment::Start, theme::TEXT_SMALL_BLACK)
                .vertically_centered(),
            close_button: Button::with_icon(theme::ICON_CLOSE)
                .styled(theme::button_header_inverted()),
            qr,
            action_bar,
            allow_next,
            background: Pad::with_background(theme::FG),
            footer: Pad::with_background(theme::BG),
        }
    }
}

impl Component for ReceiveScreen {
    type Msg = ReceiveMsg;

    fn place(&mut self, bounds: Rect) -> Rect {
        debug_assert_eq!(bounds.size(), SCREEN.size());

        let (rest, footer_area) = bounds.split_bottom(ActionBar::ACTION_BAR_HEIGHT);
        let (header_area, body_area) = rest.split_top(Header::HEADER_HEIGHT);
        let (title_area, close_area) = header_area.split_right(Self::CLOSE_BUTTON_WIDTH);

        // Largest centered square which keeps a light margin on every side.
        let body_area = body_area.inset(Insets::bottom(Self::FOOTER_GAP));
        let side = body_area
            .height()
            .min(body_area.inset(theme::SIDE_INSETS).width());
        let qr_area = Rect::from_center_and_size(body_area.center(), Offset::uniform(side));

        self.background.place(bounds);
        self.footer.place(footer_area);
        self.title
            .place(title_area.inset(Insets::left(theme::SIDE_INSETS.left)));
        self.close_button.place(close_area);
        self.qr.place(qr_area);
        self.action_bar.place(footer_area);

        bounds
    }

    fn event(&mut self, ctx: &mut EventCtx, event: Event) -> Option<Self::Msg> {
        if let Some(ButtonMsg::Clicked) = self.close_button.event(ctx, event) {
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
        self.title.render(target);
        self.close_button.render(target);
        self.qr.render(target);
        self.footer.render(target);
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
        t.child("title", &self.title);
        t.child("qr", &self.qr);
        t.child("action_bar", &self.action_bar);
    }
}
