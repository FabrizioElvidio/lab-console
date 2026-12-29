// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts

C.AbstractButton {
    id: b
    readonly property var t: appearance.colors
    property string glyph
    property string tip
    property bool primary: false
    property bool plain: false
    property bool alignStart: false
    property bool selected: false
    property bool danger: false
    property int px: 14
    property int iconSize: 17
    property color tint: primary ? t.onAccent : danger ? t.red : selected ? t.accent : plain ? t.muted : t.ink
    property color fill: primary ? (danger ? t.red : t.accent) : selected ? t.active : plain ? "transparent" : t.panel
    implicitWidth: text ? caption.implicitWidth+26+(glyph ? iconSize+8 : 0) : 36
    implicitHeight: 38
    opacity: enabled ? 1 : .48
    hoverEnabled: true
    Accessible.name: text || tip
    C.ToolTip.visible: hovered && !!tip
    C.ToolTip.text: tip
    C.ToolTip.delay: 450
    background: Rectangle {
        radius: 8
        color: b.down ? Qt.tint(b.fill,Qt.alpha(b.tint,.13)) :
            b.hovered ? (b.primary ? Qt.tint(b.fill,Qt.alpha(b.tint,.09)) : b.t.hover) : b.fill
        border.color: b.visualFocus ? b.t.accent : b.plain || b.primary || b.selected ? "transparent" : b.t.line
        border.width: b.visualFocus ? 2 : 1
    }
    contentItem: Item {
        Row {
            id: row
            spacing: 8
            x: b.alignStart ? 12 : Math.round((parent.width-width)/2)
            anchors.verticalCenter: parent.verticalCenter
            Glyph { visible: !!glyph; glyph: b.glyph; ink: b.tint; side: b.iconSize; anchors.verticalCenter: parent.verticalCenter }
            Ink {
                id: caption; text: b.text; visible: !!text; px: b.px
                width: Math.min(implicitWidth,Math.max(0,b.width-22-(b.glyph?b.iconSize+8:0)))
                anchors.verticalCenter: parent.verticalCenter
                color: b.tint; strong: b.primary || b.selected || !b.plain
            }
        }
    }
}
