//! The cover's JTOH descriptor, as an image for the TOH memory (U5): the 10 kΩ
//! ID, 8-bit addressed, 256-byte blocks. Write it to U5 on the phone with
//! Symbiosis's `toh_writer` (package `symbiosis-tools`); `toh-template-ctl
//! eeprom-image FILE` writes it to a file, and the phone package installs the
//! template's as `/usr/share/toh-templated/toh-template-eeprom.bin`.
//!
//! Header (big-endian): `JTOH`, CRC-32 over `0x08..end of payload`, vendor ID,
//! product ID, reserved, payload size; then a CBOR map payload. Everything
//! after the payload is `0xFF`, like an erased EEPROM.

pub const SIZE: usize = 256;
const HEADER: usize = 0x10;

pub struct Info<'a> {
    pub vendor_id: u16,
    pub product_id: u16,
    pub serial: &'a str,
    pub vendor_name: &'a str,
    pub product_name: &'a str,
    /// `PO` (Symbiosis: `leave_power_on`): the phone keeps 5 V on after detection.
    pub power_output: bool,
    /// `PI` (Symbiosis: `power_input_toh`): the TOH feeds power into the phone's
    /// charging input (pogo pin 1, J4 on the devkit), e.g. a Qi or battery cover.
    pub power_input: bool,
}

struct Cbor<'a> {
    buf: &'a mut [u8],
    len: usize,
    overflow: bool,
}

impl Cbor<'_> {
    fn put(&mut self, data: &[u8]) {
        match self.buf.get_mut(self.len..self.len + data.len()) {
            Some(slot) => {
                slot.copy_from_slice(data);
                self.len += data.len();
            }
            None => self.overflow = true,
        }
    }

    fn head(&mut self, major: u8, value: u32) {
        let major = major << 5;
        match value {
            0..=23 => self.put(&[major | value as u8]),
            24..=0xFF => self.put(&[major | 24, value as u8]),
            0x100..=0xFFFF => self.put(&[major | 25, (value >> 8) as u8, value as u8]),
            _ => {
                let bytes = value.to_be_bytes();
                self.put(&[major | 26, bytes[0], bytes[1], bytes[2], bytes[3]]);
            }
        }
    }

    fn text(&mut self, text: &str) {
        self.head(3, text.len() as u32);
        self.put(text.as_bytes());
    }
}

/// CRC-32 (IEEE 802.3 / zlib): reflected polynomial `0xEDB88320`, initial
/// value and final XOR `0xFFFFFFFF`.
fn crc32(bytes: &[u8]) -> u32 {
    let mut crc = !0u32;
    for &byte in bytes {
        crc ^= u32::from(byte);
        for _ in 0..8 {
            crc = (crc >> 1) ^ (0xEDB8_8320 & 0u32.wrapping_sub(crc & 1));
        }
    }
    !crc
}

/// Build the image, or `None` if the payload does not fit.
pub fn build(info: &Info) -> Option<[u8; SIZE]> {
    let mut image = [0xFFu8; SIZE];
    let mut cbor = Cbor {
        buf: &mut image[HEADER..],
        len: 0,
        overflow: false,
    };
    cbor.head(5, 6); // SC, SN, VN, PN, PO and one more below
    cbor.text("SC");
    cbor.head(0, 0); // schema version 0
    cbor.text("SN");
    cbor.text(info.serial);
    cbor.text("VN");
    cbor.text(info.vendor_name);
    cbor.text("PN");
    cbor.text(info.product_name);
    cbor.text("PO");
    cbor.put(&[if info.power_output { 0xF5 } else { 0xF4 }]);
    cbor.text("PI");
    cbor.put(&[if info.power_input { 0xF5 } else { 0xF4 }]);
    if cbor.overflow {
        return None;
    }
    let payload_len = cbor.len;

    image[..4].copy_from_slice(b"JTOH");
    image[0x08..0x0A].copy_from_slice(&info.vendor_id.to_be_bytes());
    image[0x0A..0x0C].copy_from_slice(&info.product_id.to_be_bytes());
    image[0x0C..0x0E].copy_from_slice(&0u16.to_be_bytes());
    image[0x0E..0x10].copy_from_slice(&(payload_len as u16).to_be_bytes());
    let checksum = crc32(&image[0x08..HEADER + payload_len]);
    image[4..8].copy_from_slice(&checksum.to_be_bytes());
    Some(image)
}

/// The template cover's image: [`crate::VENDOR_ID`], [`crate::PRODUCT_ID`],
/// [`crate::VENDOR_NAME`], [`crate::PRODUCT_NAME`], serial number "0".
pub fn template() -> [u8; SIZE] {
    build(&Info {
        vendor_id: crate::VENDOR_ID,
        product_id: crate::PRODUCT_ID,
        serial: "0",
        vendor_name: crate::VENDOR_NAME,
        product_name: crate::PRODUCT_NAME,
        power_output: true,
        power_input: crate::POWER_INPUT,
    })
    .expect("the template's descriptor fits in 256 bytes")
}
