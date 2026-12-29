// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"crypto/ecdh"
	"crypto/rand"
	"encoding/base64"
	"io"
	"net"
	"net/netip"
	"testing"
	"time"
)

func TestPrivatePeers(t *testing.T) {
	encode := base64.StdEncoding.EncodeToString
	x, _ := ecdh.X25519().GenerateKey(rand.Reader)
	y, _ := ecdh.X25519().GenerateKey(rand.Reader)
	port := func() int {
		sock, err := net.ListenUDP("udp4", &net.UDPAddr{IP: net.IPv4(127, 0, 0, 1)})
		if err != nil {
			t.Fatal(err)
		}
		defer sock.Close()
		return sock.LocalAddr().(*net.UDPAddr).Port
	}
	a, b := port(), port()
	for b == a {
		b = port()
	}
	conf := func(k, o *ecdh.PrivateKey, p int, local, remote string) Config {
		return Config{Private: encode(k.Bytes()), Public: encode(o.PublicKey().Bytes()), Endpoint: netip.AddrPortFrom(netip.MustParseAddr("127.0.0.1"), uint16(p)).String(), Addresses: []string{local + "/32"}, Allowed: []string{remote + "/32"}, MTU: 1380}
	}
	s, e := makeLink(conf(x, y, b, "10.32.0.1", "10.32.0.2"), a)
	if e != nil {
		t.Fatal(e)
	}
	defer s.dev.Close()
	c, e := makeLink(conf(y, x, a, "10.32.0.2", "10.32.0.1"), b)
	if e != nil {
		t.Fatal(e)
	}
	defer c.dev.Close()
	ln, e := s.stack.ListenTCPAddrPort(netip.MustParseAddrPort("10.32.0.1:8080"))
	if e != nil {
		t.Fatal(e)
	}
	defer ln.Close()
	go func() {
		sock, e := ln.Accept()
		if e == nil {
			defer sock.Close()
			io.Copy(sock, sock)
		}
	}()
	conn, e := c.dial("10.32.0.1", 8080)
	if e != nil {
		t.Fatal(e)
	}
	defer conn.Close()
	conn.SetDeadline(time.Now().Add(4 * time.Second))
	conn.Write([]byte("lab"))
	got := make([]byte, 3)
	_, e = io.ReadFull(conn, got)
	if e != nil || string(got) != "lab" {
		t.Fatal("echo failed", e)
	}
	if _, e = c.dial("127.0.0.1", 8080); e == nil {
		t.Fatal("unexpected route")
	}
}
