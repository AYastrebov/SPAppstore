// SPAppstore - one app as a tile: its picture, and its name if that is wanted. A tap installs or updates it; one that is here already
// opens its page, and so does a long touch on any. What there is to say of it is on the picture: a tick when it is on this unit, an arrow
// up when there is a newer one, pale when it is not for this unit, and the ring while it is on its way.
import QtQuick 2.0
import "Material.js" as M

Item {
    id: tile
    property var store
    property real u: store.u
    property var offer
    property var app: offer.app
    property bool named: true
    property real face: 124                       // how large the picture is
    property real rim: 0                          // what is above it
    property real way: 1                          // how far it has come in, when the tiles come
    signal sourcesAsked(var offer)

    property bool unsupported: app.supported === false && app.state !== "self"
    property bool conflict: app.state === "conflict"
    property bool newer: app.state === "update" && !unsupported
    property bool canInstall: !unsupported && (app.state === "available" || app.state === "update" || conflict)
    property var queued: store.queuedAs(app)
    property bool coming: !!queued
    property real since: store.landing.since(app.id)       // it has just been installed: how long ago, or -1
    property real gone: app.state === "installed" ? -1 : store.landing.gone(app.id)      // the same for one that has just been removed
    property bool here: app.state === "installed" || app.state === "update" || app.state === "self" || app.state === "foreign"
    // A second tap right after the first is meant for the first: only then can it be called off
    property bool settled: false
    property bool stops: settled && store.mayCancel(queued)
    onComingChanged: { settled = false; if (coming) settle.restart() }
    Timer { id: settle; interval: 900; onTriggered: tile.settled = tile.coming }

    function tapped() {
        if (coming) { if (stops) store.cancel(queued) }
        else if (!canInstall) open()
        else if (conflict ? !store.busy : store.free) { if (store.hasToChoose(offer)) sourcesAsked(offer); else store.install(app) }
    }
    function open() { store.openPageFrom(app.id, app.name, tile, icon) }

    opacity: way; scale: (0.8 + 0.2 * way) * (touch.pressed ? 0.93 : 1)
    Behavior on scale { enabled: tile.way === 1; NumberAnimation { duration: 130; easing.type: Easing.OutQuad } }
    LetterIcon {
        id: icon
        u: 1; size: tile.face; x: Math.round((tile.width - width) / 2); y: tile.rim
        picture: store.pictureOf(app); name: app.name; appId: app.id; dim: tile.unsupported; under: M.surface
        opacity: store.flying === "" + app.id ? 0 : tile.coming ? 0.32 : 1
        Behavior on opacity { enabled: store.flying === ""; NumberAnimation { duration: 220 } }
        mark: 0.34; sign: tile.newer ? "icon-update.png" : "icon-here.png"
        here: !tile.coming && (tile.here || tile.gone >= 0 && tile.gone < 280)
        landed: tile.gone >= 0 ? 1 - store.landing.part(tile.gone, 0, 280) : tile.since < 0 ? 1 : store.landing.land(tile.since)
    }
    Text {
        visible: tile.named
        anchors.top: icon.bottom; anchors.topMargin: Math.round(10 * u); width: parent.width; horizontalAlignment: Text.AlignHCenter
        elide: Text.ElideRight; textFormat: Text.PlainText; text: app.name; color: tile.unsupported ? M.text3 : M.text; font.pixelSize: 22 * u
    }
    MouseArea {
        id: touch
        property string label: (tile.coming ? (tile.stops ? "Cancel " : "Installing ") : !tile.canInstall ? "Details of " : app.state === "update" ? "Update " : "Install ") + app.name
        property var at: ({ "x": 0, "y": 0 })     // on the screen: the tile may move along with a swipe
        anchors.fill: parent
        onPressed: at = mapToItem(null, mouse.x, mouse.y)
        onClicked: {
            var p = mapToItem(null, mouse.x, mouse.y)
            if (Math.abs(p.x - at.x) < 30 * u && Math.abs(p.y - at.y) < 30 * u) tile.tapped()
        }
        onPressAndHold: tile.open()
    }
    // Only made while there is something to see in it: there are many tiles
    Loader { x: icon.x; y: icon.y; width: tile.face; height: tile.face; sourceComponent: tile.coming ? ring : null }
    Loader { x: icon.x; y: icon.y; width: tile.face; height: tile.face; sourceComponent: tile.since >= 0 && tile.since < 1430 ? tick : null }
    Component {
        id: ring
        Item {
            ProgressRing {
                u: tile.u; anchors.centerIn: parent; width: 2 * Math.round(40 * u); height: width
                property bool dropped: store.dropped(tile.queued)
                waiting: tile.coming && tile.queued.state === "waiting"; part: dropped ? 0 : tile.coming && !waiting ? store.loaded : -1
                label: dropped ? "Cancelling" : waiting ? "Waiting" : "On its way"
            }
            Rectangle {                           // it can be called off: a tap on the tile
                objectName: "crossBadge"
                width: Math.round(tile.face * 0.34); height: width; radius: width / 2; color: M.tonal; border.color: M.surface; border.width: Math.round(tile.face * 0.036)
                x: parent.width - width * 0.74; y: -width * 0.26; scale: tile.stops ? 1 : 0
                Behavior on scale { NumberAnimation { duration: 200; easing.type: Easing.OutBack } }
                Image { anchors.centerIn: parent; width: Math.round(parent.width * 0.56); height: width; smooth: true; source: "icon-clear.png" }
            }
        }
    }
    Component {
        id: tick                                  // in place of the ring, and from there to the corner, where it stays
        Item {
            id: flight
            property real way: store.landing.fly(tile.since)
            property real large: 2 * Math.round(40 * u)
            property real small: Math.round(tile.face * 0.34)
            property real side: large + (small - large) * way
            Rectangle {                           // one wave goes out from it
                property real wave: store.landing.part(tile.since, 80, 620)
                anchors.centerIn: parent; width: flight.large * (1 + 0.8 * wave); height: width; radius: width / 2; visible: wave < 1
                color: "transparent"; border.color: M.good; border.width: Math.max(1, Math.round(5 * u * (1 - wave))); opacity: 0.8 * (1 - wave)
            }
            Rectangle {
                objectName: "landingTick"
                property real from: (flight.width - flight.large) / 2
                property real to: flight.width - flight.small * 0.74
                x: from + (to - from) * flight.way; y: x; width: flight.side; height: width; radius: width / 2; color: M.good
                scale: 0.55 + 0.45 * store.landing.pop(tile.since)
                Image { anchors.centerIn: parent; width: parent.width * 0.7; height: width; smooth: true; source: "icon-here.png" }
            }
        }
    }
}
