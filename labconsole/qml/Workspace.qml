// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts

RowLayout {
    id: space
    required property var shell
    readonly property var t: shell.t
    readonly property var s: shell.s
    readonly property bool compact: width<1020
    spacing:0
    Rectangle {
        Layout.fillHeight:true; Layout.preferredWidth: space.compact?74:222
        color:space.t.rail
        ColumnLayout {
            anchors.fill:parent; anchors.margins:space.compact?12:16; spacing:6
            RowLayout {
                Layout.topMargin:10; Layout.leftMargin:8; spacing:10
                Image { source:"lab-console.svg"; sourceSize:Qt.size(68,68); Layout.preferredWidth:34; Layout.preferredHeight:34 }
                Ink { text:"Lab Console"; visible:!space.compact; strong:true; px:19; font.letterSpacing:-.4 }
            }
            Btn {
                objectName:"workspace"; Layout.fillWidth:true; Layout.topMargin:17; Layout.bottomMargin:14
                glyph:shell.demo?"box":s.privateMode?"shield":"lock"; iconSize:16
                text:space.compact?"":shell.demo?"Offline demo":s.privateMode?"WireGuard only":"Local vault"
                tip:shell.demo?"Offline demo   ·   Changes reset on exit":s.privateMode?"WireGuard only":"Local encrypted vault"
                alignStart:!space.compact; px:13
                onClicked:info.open()
                C.Popup {
                    id:info; y:parent.height+5; width:245; padding:16; focus:true
                    background: Rectangle { radius:8; color:space.t.panel; border.color:space.t.line }
                    contentItem: Ink { text:shell.demo?"All data is simulated. Exit the demo to save services in your vault.":
                                        "The vault locks after 15 minutes of inactivity. Press Ctrl+L to lock now."; wrapMode:Text.Wrap }
                }
            }
            Repeater {
                model:[["overview","Services","layers"],["plugins","Plugins","puzzle"],["activity","Activity","pulse"]]
                Btn {
                    required property var modelData
                    Layout.fillWidth:true; Layout.preferredHeight:42; objectName:modelData[0]
                    text:space.compact?"":modelData[1]; glyph:modelData[2]; tip:space.compact?modelData[1]:""
                    alignStart:!space.compact; plain:true; iconSize:19
                    selected: modelData[0]==="overview" ? (shell.adding || s.page==="resources" || (s.page==="overview"&&!shell.groupFilter)) : shell.page===modelData[0]
                    enabled: !shell.adding
                    onClicked: {
                        if(modelData[0]==="overview") shell.services("")
                        else if(modelData[0]==="plugins") shell.plugins("")
                        else shell.select("activity")
                    }
                }
            }
            Rectangle { Layout.fillWidth:true; Layout.topMargin:14; Layout.bottomMargin:10; height:1; color:space.t.line; visible:!!s.groups.length&&!space.compact }
            Ink { text:"GROUPS"; px:11; strong:true; font.letterSpacing:1.2; color:space.t.soft; Layout.leftMargin:12; Layout.bottomMargin:4; visible:!!s.groups.length&&!space.compact }
            ListView {
                Layout.fillHeight:true; Layout.fillWidth:true; clip:true; reuseItems:true
                model:space.compact ? [] : s.groups
                delegate: Btn {
                    required property string modelData
                    objectName:"group-"+modelData
                    width:ListView.view.width; height:38; plain:true; alignStart:true; glyph:"folder"
                    text:modelData; selected:shell.groupFilter===text && shell.page==="overview"; enabled:!shell.adding
                    onClicked:shell.services(modelData)
                }
                C.ScrollBar.vertical:C.ScrollBar {}
            }
            Btn {
                visible:space.compact; Layout.fillWidth:true; plain:true; glyph:space.t.mode.toLowerCase(); tip:"Appearance"
                onClicked:themes.open()
                C.Popup { id:themes; x:parent.width+8; padding:6; focus:true
                    background:Rectangle { color:space.t.panel; radius:10 }
                    contentItem: ThemeBar {} }
            }
            Ink { visible:!space.compact; text:"Appearance"; color:space.t.soft; px:12; strong:true; Layout.leftMargin:4 }
            Ink { visible:!space.compact; text:space.t.mode+(space.t.mode==="System"?"  ·  "+space.t.effective:""); color:space.t.ink; px:13; Layout.leftMargin:4; Layout.bottomMargin:4 }
            ThemeBar { visible:!space.compact; Layout.fillWidth:true }
            Rectangle { Layout.fillWidth:true; Layout.topMargin:10; Layout.bottomMargin:4; height:1; color:space.t.line }
            Btn { objectName:"lock"; text:space.compact?"":shell.demo?"Exit demo":"Lock vault"; glyph:shell.demo?"exit":"lock"
                tip:shell.demo?"Exit demo  Ctrl+L":"Lock vault  Ctrl+L"; plain:true; alignStart:!space.compact; Layout.fillWidth:true; onClicked:shell.cmd("lock") }
        }
        Rectangle { width:1; height:parent.height; anchors.right:parent.right; color:space.t.line }
    }
    ColumnLayout {
        Layout.fillWidth:true; Layout.fillHeight:true; Layout.margins:space.compact?20:30; Layout.bottomMargin:18; spacing:12
        Rectangle {
            visible:!!s.error; Layout.fillWidth:true; Layout.preferredHeight:warning.implicitHeight+20
            radius:9; color:Qt.alpha(space.t.red,.10)
            Ink { id:warning; text:s.error; color:space.t.red; width:parent.width-60; x:14; anchors.verticalCenter:parent.verticalCenter; wrapMode:Text.Wrap }
            Btn { anchors.verticalCenter:parent.verticalCenter; anchors.right:parent.right; glyph:"close"; plain:true; tip:"Dismiss"; onClicked:shell.cmd("dismiss") }
        }
        Loader {
            Layout.fillWidth:true; Layout.fillHeight:true; Layout.minimumWidth:0; Layout.minimumHeight:0
            sourceComponent: shell.page==="editor"?editor:shell.page==="overview"?overview:
                             shell.page==="picker" || shell.page==="plugins"?catalog:resources
            Component { id:editor; Editor { shell:space.shell } }
            Component { id:overview; Services { shell:space.shell } }
            Component { id:catalog; Catalog { shell:space.shell } }
            Component { id:resources; Resources { shell:space.shell } }
        }
    }
}
