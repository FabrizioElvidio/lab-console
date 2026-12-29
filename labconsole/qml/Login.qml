// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts

Rectangle {
    id: login
    required property var shell
    readonly property var t: shell.t
    readonly property bool create: !shell.s.exists
    color:t.bg
    function enter() {
        if(!shell.s.busy) shell.cmd("unlock",{newVault:create,password:pass.text,confirm:confirm.text})
    }
    RowLayout {
        anchors.centerIn: parent; spacing: Math.min(96,login.width*.065)
        ColumnLayout {
            Layout.preferredWidth: Math.min(370,login.width*.35); spacing:17
            Image { source:"lab-console.svg"; sourceSize:Qt.size(74,74); Layout.preferredWidth:58; Layout.preferredHeight:58 }
            Ink { text:"Lab Console"; px:36; strong:true; font.letterSpacing:-1 }
            Ink { text:shell.s.privateMode ? "Private workspace" : "Homelab workspace"; color:t.accent; strong:true; px:16 }
            Ink {
                text:shell.s.privateMode ? "Only WireGuard connections and local manuals are available here." :
                    "Keep your servers, clusters and tools in one place. Connections stay encrypted on this device."
                Layout.fillWidth:true; color:t.muted; wrapMode:Text.Wrap; lineHeight:1.35; px:15
            }
            Item { Layout.preferredHeight:14 }
            Ink { text:"Appearance   ·   "+t.mode; color:t.muted; px:13 }
            ThemeBar {}
        }
        Rectangle {
            Layout.preferredWidth:404; Layout.preferredHeight:fields.implicitHeight+60
            color:t.panel; radius:18; border.color:t.line
            ColumnLayout {
                id:fields; anchors.verticalCenter:parent.verticalCenter; x:30; width:parent.width-60; spacing:12
                Ink { text:login.create ? "Create your vault" : "Unlock your vault"; strong:true; px:23 }
                Ink { text:login.create ? "Use a unique passphrase of at least 12 characters. It cannot be recovered." : "Enter the passphrase for this workspace."
                      color:t.muted; Layout.fillWidth:true; wrapMode:Text.Wrap; lineHeight:1.25; Layout.bottomMargin:10 }
                Ink { text:"Passphrase"; strong:true; px:13 }
                Field { id:pass; objectName:"pass"; label:"Passphrase"; Layout.fillWidth:true; echoMode:TextInput.Password
                    Component.onCompleted:forceActiveFocus()
                    onAccepted: if(login.create) confirm.forceActiveFocus(); else login.enter()
                }
                Ink { text:"Confirm passphrase"; visible:login.create; strong:true; px:13 }
                Field { id:confirm; objectName:"confirm"; label:"Confirm passphrase"; Layout.fillWidth:true; visible:login.create; echoMode:TextInput.Password; onAccepted:login.enter() }
                Ink { text:shell.s.error; visible:!!text; color:t.red; Layout.fillWidth:true; wrapMode:Text.Wrap }
                Btn { objectName:"unlock"; primary:true; Layout.fillWidth:true; Layout.topMargin:8; enabled:!shell.s.busy
                    text:shell.s.busy?"Opening…":login.create?"Create vault":"Unlock"; glyph:"lock"; onClicked:login.enter() }
                Btn { objectName:"demo"; text:"Explore offline demo"; Layout.fillWidth:true; enabled:!shell.s.busy; onClicked:shell.cmd("demo") }
            }
        }
    }
}
