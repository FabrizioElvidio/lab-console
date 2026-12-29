// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts

ColumnLayout {
    id: editor
    required property var shell
    readonly property var t: shell.t
    readonly property var p: shell.plugin || ({kind:"Manual",icon:"book",tint:3})
    readonly property var spec: bridge.schema(p.kind)
    readonly property var old: shell.editing ? bridge.editData(shell.editing) : ({})
    readonly property bool preview: shell.demo
    readonly property string sourceLabel: spec.kube?"Kubeconfig":spec.folder?"Working tree":spec.script?"Bash script":spec.user?"Verified known_hosts":p.kind==="Custom service"?"JSON manifest":"Document"
    property string validation: ""
    function missing(field,warning) {
        validation=warning
        field.forceActiveFocus()
        area.contentItem.contentY=Math.max(0,Math.min(form.implicitHeight+40-area.height,
                                                field.mapToItem(form,0,0).y-48))
    }
    spacing:0
    function submit() {
        if (preview || shell.s.busy) return
        validation=""
        if (shell.s.error) shell.cmd("dismiss")
        if(!displayName.text.trim()) return missing(displayName,"Enter a service name.")
        if(spec.addr && !addr.text.trim()) return missing(addr, spec.user?"Enter the SSH host.":"Enter an HTTPS address.")
        if(spec.user && !username.text.trim()) return missing(username,"Enter the SSH user.")
        if(spec.file && !source.path.trim()) return missing(source, "Choose "+sourceLabel.toLowerCase()+".")
        if(spec.scheme==="pve" && !credential.text) return missing(credential,"Enter a scoped Proxmox API token.")
        if(spec.network && tunnel.on && !wg.path) {
            expand.checked=true
            return missing(wg,"Choose the WireGuard configuration file.")
        }
        shell.cmd("save",{key:shell.editing,label:displayName.text,kind:p.kind,group:group.text,
            address:addr.text,file:source.path,user:username.text,context:ctx.text,namespace:ns.text,args:args.text,
            private:tunnel.on,wg:wg.path,ca:authority.path,token:credential.text,writes:writes.on,preferred:first.currentText,
            clientCert:clientPair.on?clientCert.path:"",clientKey:clientPair.on?clientKey.path:""})
    }
    component Caption: Ink { px:13; strong:true; Layout.topMargin:6 }
    component Pair: ColumnLayout { spacing:7; Layout.fillWidth:true; Layout.preferredWidth:1 }
    RowLayout {
        Layout.fillWidth:true; Layout.bottomMargin:20; spacing:12
        Btn { glyph:"back"; tip:"Back"; plain:true; onClicked:shell.back() }
        Ink { text:shell.editing?"Edit service":"Add service"; strong:true; px:26; font.letterSpacing:-.5 }
        Item { Layout.fillWidth:true }
        Ink { text:shell.editing || shell.returnPage==="plugins" ? "Connection settings" : "Step 2 of 2"; color:editor.t.soft; px:13 }
        Btn { plain:true; glyph:"close"; tip:"Cancel"; objectName:"cancel"; onClicked:shell.cancelForm() }
    }
    Rectangle { Layout.fillWidth:true; height:1; color:editor.t.line }
    C.ScrollView {
        id:area
        Layout.fillWidth:true; Layout.fillHeight:true; Layout.minimumHeight:0
        clip:true; contentWidth:availableWidth; contentHeight:form.implicitHeight+40
        C.ScrollBar.horizontal.policy:C.ScrollBar.AlwaysOff
        ColumnLayout {
            id:form
            width:Math.min(area.availableWidth-22,730); x:Math.floor((area.availableWidth-width)/2); y:20; spacing:16
            RowLayout {
                Layout.fillWidth:true; spacing:15
                Mark { record:editor.p; side:52 }
                ColumnLayout {
                    Layout.fillWidth:true; spacing:4
                    Ink { text:editor.p.kind; px:20; strong:true; Layout.fillWidth:true }
                    Ink { text:editor.spec.hint; wrapMode:Text.Wrap; color:editor.t.muted; Layout.fillWidth:true; px:13; lineHeight:1.2 }
                }
            }
            Ink {
                visible:!!shell.editing || editor.preview; Layout.fillWidth:true; wrapMode:Text.Wrap
                color:editor.preview?editor.t.accent:editor.t.amber; px:13
                text:editor.preview?"Demo preview. Exit the demo and unlock your vault to enter connection details.":
                    "Saving replaces this connection. Re-enter credentials and any CA, client certificate or tunnel file. Actions default to off."
            }
            Rectangle {
                Layout.fillWidth:true; implicitHeight:fields.implicitHeight+40
                color:editor.t.panel; border.color:editor.t.line; radius:13
                ColumnLayout {
                    id:fields; x:22; y:17; width:parent.width-44; spacing:8
                    enabled:!editor.preview
                    RowLayout {
                        Layout.fillWidth:true; spacing:16
                        Pair {
                            Caption { text:"Service name" }
                            Field { id:displayName; objectName:"profileName"; label:"Service name"; placeholderText:"e.g. Home lab"; maximumLength:65; Layout.fillWidth:true
                                text:editor.old.label||""; Component.onCompleted:if(!editor.preview)forceActiveFocus() }
                        }
                        Pair {
                            Caption { text:"Group   ·   Optional" }
                            Field { id:group; objectName:"serviceGroup"; label:"Group"; placeholderText:"e.g. Production"; maximumLength:40; Layout.fillWidth:true
                                text:editor.old.group||shell.groupFilter||"" }
                        }
                    }
                    Caption { visible:editor.spec.addr; text:editor.spec.user?"Host and port":"HTTPS address" }
                    Field { id:addr; objectName:"address"; visible:editor.spec.addr; Layout.fillWidth:true; text:editor.old.address||""
                        label:editor.spec.user?"Host and port":"HTTPS address"
                        placeholderText:editor.spec.user?"server.example:22":editor.spec.scheme==="pve"?"https://pve.example:8006":"https://service.example" }
                    Caption { visible:editor.spec.user; text:"SSH user" }
                    Field { id:username; visible:editor.spec.user; text:editor.old.user||""; label:"SSH user"; placeholderText:"Username"; Layout.fillWidth:true }
                    Caption { visible:editor.spec.file; text:editor.sourceLabel }
                    FileField { id:source; objectName:"file"; visible:editor.spec.file; folder:editor.spec.folder; label:editor.sourceLabel; path:editor.old.file||""; Layout.fillWidth:true }
                    Caption { visible:editor.spec.script; text:"Switches   ·   Optional" }
                    Field { id:args; visible:editor.spec.script; text:editor.old.args||""; placeholderText:"--check --status --verify --start"; label:"Switches"; Layout.fillWidth:true }
                    RowLayout {
                        Layout.fillWidth:true; spacing:16; visible:editor.spec.kube
                        Pair {
                            Caption { text:"Context" }
                            Field { id:ctx; label:"Context"; placeholderText:"Current context"; text:editor.old.context||""; Layout.fillWidth:true }
                        }
                        Pair {
                            Caption { text:"Namespace" }
                            Field { id:ns; label:"Namespace"; placeholderText:"All namespaces"; text:editor.old.namespace||""; Layout.fillWidth:true }
                        }
                    }
                    Caption { visible:editor.spec.auth; text:editor.spec.scheme==="pve"?"Proxmox API token":"Credential   ·   "+(editor.spec.scheme||"As defined in manifest") }
                    Field { id:credential; objectName:"credential"; label:"Credential"; visible:editor.spec.auth; placeholderText:editor.spec.placeholder
                        echoMode:TextInput.Password; Layout.fillWidth:true }
                    Caption { visible:first.visible; text:"Open first" }
                    Pick { id:first; objectName:"firstView"; Accessible.name:"Open first"; Layout.fillWidth:true; model:editor.spec.views
                        visible:model.length>1; currentIndex:Math.max(0,model.indexOf(editor.old.preferred||"")) }
                }
            }
            Rectangle {
                Layout.fillWidth:true; visible:editor.spec.ca || editor.spec.network || editor.spec.writes
                color:editor.t.panel; border.color:editor.t.line; radius:13
                implicitHeight:advanced.implicitHeight+22
                ColumnLayout {
                    id:advanced; x:18; y:11; width:parent.width-36; spacing:10
                    Btn { id:expand; objectName:"advanced"; Layout.fillWidth:true; alignStart:true; plain:true
                        text:"Advanced settings"; glyph:checked?"down":"right"; checkable:true
                        checked:shell.s.privateMode || !!editor.old.private
                        tint:editor.t.ink }
                    ColumnLayout {
                        visible:expand.checked; enabled:!editor.preview
                        Layout.fillWidth:true; Layout.margins:5; spacing:10
                        Caption { visible:editor.spec.ca; text:"Trusted CA certificate   ·   Optional" }
                        FileField { id:authority; label:"Trusted CA certificate"; Layout.fillWidth:true; visible:editor.spec.ca }
                        RowLayout {
                            visible:editor.spec.ca; Layout.fillWidth:true
                            Ink { text:"TLS client authentication"; Layout.fillWidth:true }
                            Toggle { id:clientPair; text:"Use a TLS client certificate"; onClicked:on=!on }
                        }
                        Caption { text:"Client certificate"; visible:clientPair.on }
                        FileField { id:clientCert; label:"Client certificate"; Layout.fillWidth:true; visible:clientPair.on }
                        Caption { text:"Private key"; visible:clientPair.on }
                        FileField { id:clientKey; label:"Private key"; Layout.fillWidth:true; visible:clientPair.on }
                        RowLayout {
                            visible:editor.spec.network; Layout.fillWidth:true
                            Ink { text:"Dedicated in-app WireGuard peer"; Layout.fillWidth:true }
                            Toggle { id:tunnel; text:"Use WireGuard"; enabled:!shell.s.privateMode
                                on:shell.s.privateMode || !!editor.old.private; onClicked:on=!on }
                        }
                        Ink { visible:wg.visible; Layout.fillWidth:true; color:editor.t.muted; px:13; wrapMode:Text.Wrap
                            text:shell.s.privateMode?"Use a dedicated peer key and a numeric endpoint IP. Private names require tunnel DNS.":"Use a dedicated key and address. The endpoint may use host DNS. Private names require tunnel DNS." }
                        FileField { id:wg; label:"WireGuard configuration"; visible:editor.spec.network && tunnel.on; Layout.fillWidth:true }
                        RowLayout {
                            visible:editor.spec.writes; Layout.fillWidth:true
                            Ink { text:"Allow actions after review"; Layout.fillWidth:true }
                            Toggle { id:writes; text:"Allow reviewed actions"; onClicked:on=!on }
                        }
                        Ink { visible:writes.on; text:"Use narrowly scoped credentials. Confirmed actions can change live services."
                            color:editor.t.amber; px:13; Layout.fillWidth:true; wrapMode:Text.Wrap }
                    }
                }
            }
        }
    }
    Rectangle { Layout.fillWidth:true; height:1; color:editor.t.line }
    RowLayout {
        Layout.fillWidth:true; Layout.topMargin:14; spacing:10
        Glyph { glyph:editor.validation?"info":"lock"; ink:editor.validation?editor.t.red:editor.t.soft; side:16; Layout.preferredWidth:16; Layout.preferredHeight:16 }
        Ink { text:editor.validation || (editor.preview?"Preview only":"Saved locally. No automatic refresh."); color:editor.validation?editor.t.red:editor.t.muted; px:13; wrapMode:Text.Wrap; Layout.fillWidth:true }
        Btn { text:"Cancel"; onClicked:shell.cancelForm() }
        Btn { objectName:"save"; primary:true; text:shell.editing?"Save changes":"Save service"; enabled:!editor.preview && !shell.s.busy; onClicked:editor.submit() }
    }
}
