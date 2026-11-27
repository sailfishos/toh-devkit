//! The template's TOH descriptor (`toh_client::image`), the image toh_writer
//! writes into the board's TOH memory (U5), parsed by Symbiosis's own parser,
//! as the phone does when the cover is attached. Linux only: Symbiosis builds
//! there only.
#![cfg(target_os = "linux")]

#[test]
fn symbiosis_parses_the_template_descriptor() {
    let descriptor = toh_client::image::template();
    let info = symbiosis::toh::Info::parse_from_bytes(&descriptor).unwrap();
    println!("{info:#?}");
    assert_eq!(
        (info.vendor_id, info.product_id),
        (toh_client::VENDOR_ID, toh_client::PRODUCT_ID)
    );
    assert_eq!(info.leave_power_on, Some(true));
}
