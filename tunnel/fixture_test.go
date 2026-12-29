// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"crypto/ecdh"
	"crypto/rand"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"io"
	"net"
	"net/netip"
	"os"
	"strconv"
	"testing"
	"time"
)

// Test-only counterpart of the packaged client. The only possible upstream is
// the ephemeral TLS test server on this machine's IPv4 loopback.
func TestFixturePeer(t *testing.T) {
	ps := os.Getenv("LAB_TEST_HTTPS")
	if ps == "" {
		t.Skip("used by Python integration suite")
	}
	pt, err := strconv.ParseUint(ps, 10, 16)
	if err != nil || pt < 1024 {
		t.Fatal("port")
	}
	a, _ := ecdh.X25519().GenerateKey(rand.Reader)
	b, _ := ecdh.X25519().GenerateKey(rand.Reader)
	enc := base64.StdEncoding.EncodeToString
	sock, err := net.ListenUDP("udp4", &net.UDPAddr{IP: net.IPv4(127, 0, 0, 1)})
	if err != nil {
		t.Fatal(err)
	}
	port := sock.LocalAddr().(*net.UDPAddr).Port
	sock.Close()
	server := Config{Private: enc(a.Bytes()), Public: enc(b.PublicKey().Bytes()), Endpoint: "127.0.0.1:9", Addresses: []string{"10.32.0.1/32"}, Allowed: []string{"10.32.0.2/32"}, MTU: 1380}
	client := Config{Private: enc(b.Bytes()), Public: enc(a.PublicKey().Bytes()), Endpoint: fmt.Sprintf("127.0.0.1:%d", port), Addresses: []string{"10.32.0.2/32"}, Allowed: []string{"10.32.0.1/32"}, MTU: 1380}
	s, err := makeLink(server, port)
	if err != nil {
		t.Fatal(err)
	}
	defer s.dev.Close()
	ln, err := s.stack.ListenTCPAddrPort(netip.MustParseAddrPort("10.32.0.1:443"))
	if err != nil {
		t.Fatal(err)
	}
	defer ln.Close()
	go func() {
		for {
			down, e := ln.Accept()
			if e != nil {
				return
			}
			go func(d net.Conn) {
				defer d.Close()
				up, e := net.DialTimeout("tcp4", "127.0.0.1:"+ps, 3*time.Second)
				if e != nil {
					return
				}
				defer up.Close()
				go io.Copy(up, d)
				io.Copy(d, up)
			}(down)
		}
	}()
	json.NewEncoder(os.Stdout).Encode(client)
	var in [1]byte
	os.Stdin.Read(in[:])
}
