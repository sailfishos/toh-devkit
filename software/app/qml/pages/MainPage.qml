import QtQuick 2.0
import Sailfish.Silica 1.0

Page {
    SilicaFlickable {
        anchors.fill: parent
        contentHeight: column.height + Theme.paddingLarge

        PullDownMenu {
            MenuItem {
                text: app.virtualCover ? "Use the real cover" : "Use a virtual cover"
                onClicked: app.useVirtual(!app.virtualCover)
            }
            MenuItem {
                visible: app.virtualCover
                text: "Press the virtual button"
                onClicked: app.pressVirtualButton()
            }
        }

        Column {
            id: column
            width: parent.width
            spacing: Theme.paddingMedium

            PageHeader { title: "TOH template" }

            Label {
                x: Theme.horizontalPageMargin
                width: parent.width - 2 * x
                wrapMode: Text.Wrap
                color: Theme.errorColor
                visible: app.lastError !== ""
                text: "No cover: " + app.lastError
            }

            SectionHeader { text: app.virtualCover ? "Cover (virtual)" : "Cover" }
            DetailItem { label: "Firmware"; value: app.firmware || "-" }
            DetailItem { label: "Button"; value: app.button ? "pressed" : "up" }
            DetailItem { label: "Phone 5 V"; value: app.phone5v ? "present" : "off" }
            DetailItem { label: "Uptime"; value: (app.uptime / 1000).toFixed(1) + " s" }

            TextSwitch {
                text: "LED"
                description: "The cover's LED (D2 on GP18), and the Pico 2's own"
                checked: app.led
                automaticCheck: false
                onClicked: app.setLed(!app.led)
            }

            SectionHeader { text: "Events" }
            Repeater {
                model: app.events
                DetailItem { label: modelData.time; value: modelData.code === 1 ? "button pressed" : "event " + modelData.code }
            }
            Label {
                x: Theme.horizontalPageMargin
                visible: app.events.length === 0
                color: Theme.secondaryColor
                text: "None yet: press the cover's button (SW1, GP16)"
            }
        }
        VerticalScrollDecorator { }
    }
}
