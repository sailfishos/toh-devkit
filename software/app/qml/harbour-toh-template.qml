// The Other Half devkit: template app. Talks to the template service
// (org.sailfishos.TohTemplate1), which talks to the cover: the real one on the
// phone's TOH connector, or a virtual one (development builds of the service).
import QtQuick 2.0
import Sailfish.Silica 1.0
import Nemo.DBus 2.0
import "pages"

ApplicationWindow {
    id: app

    // The cover as the service reports it.
    property string firmware: ""
    property bool button: false
    property bool phone5v: false
    property int uptime: 0
    property bool led: false
    property bool virtualCover: false
    property string lastError: ""
    property var events: []

    DBusInterface {
        id: service
        bus: DBus.SystemBus
        service: "org.sailfishos.TohTemplate1"
        path: "/org/sailfishos/TohTemplate1"
        iface: "org.sailfishos.TohTemplate1"
        signalsEnabled: true

        // The service's Event signal: something happened on the cover.
        function event(code) {
            var e = app.events.slice(0)
            e.unshift({ code: code, time: new Date().toLocaleTimeString() })
            app.events = e.slice(0, 20)
            app.refresh()
        }
    }

    function failed(error, message) {
        lastError = message || String(error)
    }

    function refresh() {
        service.call("Info", [], function (protocol, name, major, minor) {
            firmware = name + " " + major + "." + minor + " (protocol " + protocol + ")"
            lastError = ""
        }, failed)
        service.call("ReadInputs", [], function (b, p, u) {
            button = b; phone5v = p; uptime = u
        }, failed)
        service.call("Led", [], function (state) { led = state }, failed)
        virtualCover = service.getProperty("Virtual") === true
    }

    function setLed(on) {
        service.typedCall("SetLed", [{ "type": "b", "value": on }], function (state) {
            led = state
        }, failed)
    }

    // Development builds of the service: run the template firmware in the emulator.
    function useVirtual(on) {
        if (on) {
            service.call("StartVirtual", [], refresh, failed)
        } else {
            service.call("StopVirtual", [], refresh, failed)
        }
    }

    function pressVirtualButton() {
        service.typedCall("SetVirtualButton", [{ "type": "b", "value": true }], function () {
            service.typedCall("SetVirtualButton", [{ "type": "b", "value": false }], function () {}, failed)
        }, failed)
    }

    Timer {
        interval: 1000; running: Qt.application.active; repeat: true; triggeredOnStart: true
        onTriggered: app.refresh()
    }

    initialPage: Component { MainPage { } }
    cover: Qt.resolvedUrl("cover/CoverPage.qml")
    allowedOrientations: defaultAllowedOrientations
}
