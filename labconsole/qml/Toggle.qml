// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts

C.AbstractButton {
    id: tog
    property bool on: false
    readonly property var t: appearance.colors
    implicitWidth: 46; implicitHeight: 34
    hoverEnabled: true
    Accessible.role: Accessible.CheckBox
    Accessible.name: text
    Accessible.checkable: true
    Accessible.checked: on
    opacity: enabled ? 1 : .5
    background: Rectangle {
        color: "transparent"; radius: 8; border.color: tog.visualFocus ? tog.t.accent : "transparent"
    }
    contentItem: Item {
        Rectangle {
            anchors.centerIn: parent; width: 38; height: 22; radius: 11
            color: tog.on ? tog.t.accent : tog.t.soft
            Rectangle {
                x: tog.on ? 19 : 3; y: 3; width: 16; height: width; radius: 8
                color: tog.on ? tog.t.onAccent : tog.t.panel
            }
        }
    }
}
