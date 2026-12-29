// SPDX-License-Identifier: GPL-3.0-or-later
// Private IPC only. Each forwarded connection arrives as an already-open fd.
package main

import (
	"context"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/netip"
	"os"
	"strconv"
	"strings"
	"syscall"
	"time"

	"golang.zx2c4.com/wireguard/conn"
	"golang.zx2c4.com/wireguard/device"
	"golang.zx2c4.com/wireguard/tun/netstack"
)

type Config struct {
	Private, Public, Psk, Endpoint string
	Addresses, DNS, Allowed        []string
	MTU, Keepalive                 int
}

// A session owns only datagram sockets. No system route monitor or netlink dependency.
type sessionBind struct{ conn.Bind }
type link struct {
	dev       *device.Device
	stack     *netstack.Net
	permitted []netip.Prefix
}

func key(s string) (string, error) {
	b, e := base64.StdEncoding.Strict().DecodeString(s)
	if e != nil || len(b) != 32 || strings.Trim(string(b), "\x00") == "" {
		return "", errors.New("key")
	}
	return hex.EncodeToString(b), nil
}
func makeLink(c Config, port int) (*link, error) {
	priv, e := key(c.Private)
	if e != nil {
		return nil, e
	}
	pub, e := key(c.Public)
	if e != nil {
		return nil, e
	}
	if len(c.Addresses) == 0 || len(c.Allowed) == 0 || c.MTU < 1280 || c.MTU > 1500 || c.Keepalive < 0 || c.Keepalive > 65535 {
		return nil, errors.New("config")
	}
	var local, dns []netip.Addr
	for _, s := range c.Addresses {
		p, e := netip.ParsePrefix(s)
		if e != nil {
			return nil, e
		}
		local = append(local, p.Addr())
	}
	for _, s := range c.DNS {
		p, e := netip.ParseAddr(s)
		if e != nil {
			return nil, e
		}
		dns = append(dns, p)
	}
	var cfg strings.Builder
	fmt.Fprintf(&cfg, "private_key=%s\nlisten_port=%d\nreplace_peers=true\npublic_key=%s\n", priv, port, pub)
	if c.Psk != "" {
		p, e := key(c.Psk)
		if e != nil {
			return nil, e
		}
		fmt.Fprintf(&cfg, "preshared_key=%s\n", p)
	}
	host, ps, e := net.SplitHostPort(c.Endpoint)
	if e != nil || host == "" {
		return nil, errors.New("endpoint")
	}
	pt, e := strconv.ParseUint(ps, 10, 16)
	if e != nil || pt == 0 {
		return nil, errors.New("port")
	}
	// Only the public peer endpoint is resolved on the host.
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	ips, e := net.DefaultResolver.LookupNetIP(ctx, "ip", host)
	if e != nil || len(ips) == 0 {
		return nil, errors.New("peer DNS")
	}
	fmt.Fprintf(&cfg, "endpoint=%s\npersistent_keepalive_interval=%d\n", netip.AddrPortFrom(ips[0].Unmap(), uint16(pt)), c.Keepalive)
	l := &link{}
	for _, s := range c.Allowed {
		p, e := netip.ParsePrefix(s)
		if e != nil {
			return nil, e
		}
		l.permitted = append(l.permitted, p.Masked())
		fmt.Fprintf(&cfg, "allowed_ip=%s\n", p.Masked())
	}
	tun, stack, e := netstack.CreateNetTUN(local, dns, c.MTU)
	if e != nil {
		return nil, e
	}
	l.stack = stack
	l.dev = device.NewDevice(tun, sessionBind{conn.NewDefaultBind()}, device.NewLogger(device.LogLevelSilent, ""))
	if e = l.dev.IpcSet(cfg.String()); e == nil {
		e = l.dev.Up()
	}
	if e != nil {
		l.dev.Close()
		return nil, e
	}
	return l, nil
}
func (l *link) dial(host string, port uint16) (net.Conn, error) {
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	var answers []string
	if ip, e := netip.ParseAddr(host); e == nil {
		answers = []string{ip.String()}
	} else {
		var err error
		answers, err = l.stack.LookupContextHost(ctx, host)
		if err != nil {
			return nil, err
		}
	}
	for _, s := range answers {
		ip, e := netip.ParseAddr(s)
		if e != nil {
			continue
		}
		for _, p := range l.permitted {
			if p.Contains(ip) {
				c, e := l.stack.DialContextTCPAddrPort(ctx, netip.AddrPortFrom(ip, port))
				if e == nil {
					return c, nil
				}
				break
			}
		}
	}
	return nil, errors.New("private route failed")
}
func serve(l *link, fd int, b []byte) {
	f := os.NewFile(uintptr(fd), "connection")
	client, e := net.FileConn(f)
	f.Close()
	if e != nil {
		return
	}
	defer client.Close()
	var dst struct {
		Host string
		Port uint16
	}
	if json.Unmarshal(b, &dst) != nil || dst.Host == "" || dst.Port == 0 {
		return
	}
	remote, e := l.dial(dst.Host, dst.Port)
	if e != nil {
		client.Write([]byte{0})
		return
	}
	defer remote.Close()
	if _, e = client.Write([]byte{1}); e != nil {
		return
	}
	done := make(chan bool, 2)
	forward := func(to, from net.Conn) {
		io.Copy(to, from)
		if c, ok := to.(interface{ CloseWrite() error }); ok {
			c.CloseWrite()
		}
		done <- true
	}
	go forward(client, remote)
	go forward(remote, client)
	<-done
	select {
	case <-done:
	case <-time.After(2 * time.Second):
	}
}
func main() {
	if len(os.Args) != 2 {
		return
	}
	fd, e := strconv.Atoi(os.Args[1])
	if e != nil || fd < 3 {
		return
	}
	f := os.NewFile(uintptr(fd), "control")
	ctrl, e := net.FileConn(f)
	f.Close()
	if e != nil {
		return
	}
	ch, ok := ctrl.(*net.UnixConn)
	if !ok {
		return
	}
	defer ch.Close()
	b := make([]byte, 32768)
	n, e := ch.Read(b)
	if e != nil {
		return
	}
	var cfg Config
	if json.Unmarshal(b[:n], &cfg) != nil {
		return
	}
	l, e := makeLink(cfg, 0)
	if e != nil {
		return
	}
	defer l.dev.Close()
	cfg = Config{}
	clear(b)
	if _, e = ch.Write([]byte{1}); e != nil {
		return
	}
	for {
		oob := make([]byte, syscall.CmsgSpace(4))
		n, m, flags, _, e := ch.ReadMsgUnix(b, oob)
		if e != nil || n == 0 || flags&(syscall.MSG_CTRUNC|syscall.MSG_TRUNC) != 0 {
			return
		}
		msgs, e := syscall.ParseSocketControlMessage(oob[:m])
		if e != nil || len(msgs) != 1 {
			return
		}
		fds, e := syscall.ParseUnixRights(&msgs[0])
		if e != nil || len(fds) != 1 {
			return
		}
		go serve(l, fds[0], append([]byte(nil), b[:n]...))
	}
}
