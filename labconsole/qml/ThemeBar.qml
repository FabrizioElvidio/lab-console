// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts

Rectangle {
    id: bar
    readonly property var t: appearance.colors
    implicitWidth: 176; implicitHeight: t.mode==="System" ? 76 : 40
    radius: 10; color: t.inset; border.color: t.line
    Row {
        anchors.horizontalCenter: parent.horizontalCenter; y:4
        Repeater {
            model: ["System","Light","Dark","Black"]
            Btn {
                required property string modelData
                objectName: "theme-"+modelData
                width: (bar.width-8)/4; height: 32
                plain: true; selected: bar.t.mode===modelData
                tip: modelData==="System" ? "Follow system appearance" : modelData+" theme"
                glyph: modelData.toLowerCase()
                onClicked: appearance.choose(modelData)
            }
        }
    }
    RowLayout {
        x:10; y:38; width:parent.width-15; height:34
        visible:bar.t.mode==="System"
        Ink { text:"Black when dark"; px:12; Layout.fillWidth:true; color:bar.t.muted }
        Toggle { objectName:"systemBlack"; on:bar.t.systemBlack; text:"Use black for the system dark scheme"
            onClicked:appearance.systemBlack(!on) }
    }
}
