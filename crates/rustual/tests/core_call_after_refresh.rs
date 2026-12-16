//! `Ctx::call_after_refresh` runs after the next layout (sizes known), unlike a zero-delay timer;
//! the app root gets `Resize` at startup, as in Textual.

use rustual::prelude::*;
use std::sync::{Arc, Mutex};

type Log = Arc<Mutex<Vec<String>>>;

struct Probe {
    log: Log,
}
impl Widget for Probe {
    fn on_mount(&mut self, ctx: &mut Ctx) {
        let log = self.log.clone();
        log.lock().unwrap().push(format!("mount {:?}", ctx.size()));
        ctx.call_after_refresh::<Probe>(move |_, ctx| {
            log.lock().unwrap().push(format!("after {:?}", ctx.size()));
        });
    }
}

struct Root {
    log: Log,
}
impl Widget for Root {
    fn compose(&mut self) -> Vec<Child> {
        compose![Child::from(Probe {
            log: self.log.clone()
        })]
    }
    fn on_event(&mut self, event: &Event, _ctx: &mut Ctx) -> Flow {
        if let Event::Resize(size) = event {
            self.log.lock().unwrap().push(format!("resize {size:?}"));
        }
        Flow::Continue
    }
}

#[tokio::test]
async fn call_after_refresh_sees_the_laid_out_size() {
    let log: Log = Default::default();
    let _p = App::new(Root { log: log.clone() })
        .test(Size::new(40, 10))
        .await;
    let entries = log.lock().unwrap().clone();
    let after: Vec<_> = entries.iter().filter(|e| e.starts_with("after")).collect();
    assert_eq!(after.len(), 1, "{entries:?}");
    // A Probe fills the 40x10 screen; at mount it had no size yet.
    assert_eq!(
        after[0], "after Size { width: 40, height: 10 }",
        "{entries:?}"
    );
}

#[tokio::test]
async fn root_gets_resize_at_startup() {
    let log: Log = Default::default();
    let _p = App::new(Root { log: log.clone() })
        .test(Size::new(40, 10))
        .await;
    let entries = log.lock().unwrap().clone();
    assert!(
        entries.iter().any(|e| e.starts_with("resize")),
        "{entries:?}"
    );
}
