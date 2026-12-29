// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts

Rectangle {
    property var record: ({})
    property int side: 40
    readonly property color tone: appearance.colors.tints[record.tint || 0]
    implicitWidth: side; implicitHeight: side; radius: Math.round(side*.28)
    color: Qt.alpha(tone,.12)
    Glyph { anchors.centerIn: parent; glyph: record.icon||"box"; ink: parent.tone; side: Math.round(parent.side*.57) }
}
