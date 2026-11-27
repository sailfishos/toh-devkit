import QtQuick 2.0
import Sailfish.Silica 1.0

CoverBackground {
    Column {
        anchors.centerIn: parent
        width: parent.width - 2 * Theme.paddingLarge
        spacing: Theme.paddingSmall
        Label { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: "TOH template" }
        Label { width: parent.width; horizontalAlignment: Text.AlignHCenter; color: Theme.secondaryColor
                text: app.firmware ? (app.button ? "button pressed" : "button up") : "no cover" }
        Label { width: parent.width; horizontalAlignment: Text.AlignHCenter; color: Theme.secondaryColor
                text: app.events.length + " events" }
    }
}
