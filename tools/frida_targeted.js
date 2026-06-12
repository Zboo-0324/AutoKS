/**
 * Frida 精准Hook - 只捕获关键网络函数
 */

'use strict';

console.log('[*] Targeted Hook v1.0');

var ws2 = Process.findModuleByName('ws2_32.dll');
if (!ws2) { console.log('[-] ws2_32.dll not found'); }

// 只Hook这些关键函数
var targets = {
    'connect': true,
    'WSAConnect': true,
    'ConnectEx': true,
    'send': true,
    'WSASend': true,
    'WSASendTo': true,
    'sendto': true,
    'recv': true,
    'WSARecv': true,
    'WSARecvFrom': true,
    'recvfrom': true,
    'closesocket': true,
    'socket': true,
    'WSASocketA': true,
    'WSASocketW': true,
    'bind': true,
    'listen': true,
    'accept': true,
    'gethostbyname': true,
    'getaddrinfo': true,
};

if (ws2) {
    ws2.enumerateExports().forEach(function(exp) {
        if (targets[exp.name]) {
            try {
                Interceptor.attach(exp.address, {
                    onEnter: function(args) {
                        var info = exp.name;

                        if (exp.name === 'connect' || exp.name === 'WSAConnect') {
                            try {
                                var sa = args[1];
                                var family = sa.readU16();
                                if (family === 2) {
                                    var port = (sa.add(2).readU8() << 8) | sa.add(3).readU8();
                                    var ip = [];
                                    for (var i = 0; i < 4; i++) ip.push(sa.add(4+i).readU8());
                                    info += ' -> ' + ip.join('.') + ':' + port;
                                }
                            } catch(e) {}
                        }
                        else if (exp.name === 'socket' || exp.name.indexOf('Socket') !== -1) {
                            info += ' type=' + args[1].toInt32() + ' proto=' + args[2].toInt32();
                        }
                        else if (exp.name === 'send' || exp.name === 'sendto') {
                            var len = args[2].toInt32();
                            this.buf = args[1];
                            this.len = len;
                            info += ' len=' + len;
                            if (len > 0 && len < 10000) {
                                try {
                                    var data = args[1].readByteArray(len);
                                    var arr = new Uint8Array(data);
                                    info += '\n  Hex: ' + Array.from(arr.slice(0, 60)).map(function(b){return ('0'+b.toString(16)).slice(-2)}).join(' ');
                                    var text = new TextDecoder('utf-8', {fatal: false}).decode(data);
                                    if (text.length > 2) info += '\n  Text: ' + text.substring(0, 100);
                                } catch(e) {}
                            }
                        }
                        else if (exp.name === 'WSASend' || exp.name === 'WSASendTo') {
                            try {
                                var wsabuf = args[1];
                                var count = args[2].toInt32();
                                info += ' bufs=' + count;
                                for (var i = 0; i < Math.min(count, 3); i++) {
                                    var bufPtr = wsabuf.add(i * 8).readPointer();
                                    var bufLen = wsabuf.add(i * 8 + 4).toInt32();
                                    info += '\n  buf[' + i + '] len=' + bufLen;
                                    if (bufLen > 0 && bufLen < 5000) {
                                        var data = bufPtr.readByteArray(bufLen);
                                        var arr = new Uint8Array(data);
                                        info += '\n  Hex: ' + Array.from(arr.slice(0, 60)).map(function(b){return ('0'+b.toString(16)).slice(-2)}).join(' ');
                                        var text = new TextDecoder('utf-8', {fatal: false}).decode(data);
                                        if (text.length > 2) info += '\n  Text: ' + text.substring(0, 100);
                                    }
                                }
                            } catch(e) {}
                        }
                        else if (exp.name === 'recv' || exp.name === 'recvfrom') {
                            this.buf = args[1];
                            this.len = args[2].toInt32();
                            info += ' maxlen=' + this.len;
                        }
                        else if (exp.name === 'WSARecv' || exp.name === 'WSARecvFrom') {
                            this.wsabuf = args[1];
                            this.count = args[2].toInt32();
                            info += ' bufs=' + this.count;
                        }
                        else if (exp.name === 'gethostbyname') {
                            try { info += ' name=' + args[0].readAnsiString(); } catch(e) {}
                        }
                        else if (exp.name === 'getaddrinfo') {
                            try { info += ' name=' + args[0].readAnsiString(); } catch(e) {}
                        }

                        console.log('\n[NET] ' + info);
                    },
                    onLeave: function(retval) {
                        if (exp.name === 'recv' || exp.name === 'recvfrom') {
                            var received = retval.toInt32();
                            if (received > 0 && received < 10000 && this.buf) {
                                try {
                                    var data = this.buf.readByteArray(received);
                                    var arr = new Uint8Array(data);
                                    console.log('[NET] ' + exp.name + ' received ' + received + ' bytes');
                                    console.log('  Hex: ' + Array.from(arr.slice(0, 60)).map(function(b){return ('0'+b.toString(16)).slice(-2)}).join(' '));
                                    var text = new TextDecoder('utf-8', {fatal: false}).decode(data);
                                    if (text.length > 2) console.log('  Text: ' + text.substring(0, 100));
                                } catch(e) {}
                            }
                        }
                        else if (exp.name === 'WSARecv' || exp.name === 'WSARecvFrom') {
                            var err = retval.toInt32();
                            if (err === 0 && this.wsabuf) {
                                try {
                                    for (var i = 0; i < Math.min(this.count, 3); i++) {
                                        var bufPtr = this.wsabuf.add(i * 8).readPointer();
                                        var bufLen = this.wsabuf.add(i * 8 + 4).toInt32();
                                        if (bufLen > 0 && bufLen < 5000) {
                                            var data = bufPtr.readByteArray(Math.min(bufLen, 200));
                                            var arr = new Uint8Array(data);
                                            console.log('[NET] WSARecv buf[' + i + '] ' + bufLen + ' bytes');
                                            console.log('  Hex: ' + Array.from(arr.slice(0, 60)).map(function(b){return ('0'+b.toString(16)).slice(-2)}).join(' '));
                                        }
                                    }
                                } catch(e) {}
                            }
                        }
                        else if (exp.name === 'connect') {
                            console.log('[NET] connect returned: ' + retval.toInt32() + ' (0=success, -1=error)');
                        }
                    }
                });
                console.log('[+] ' + exp.name);
            } catch(e) {}
        }
    });
}

// Hook wininet (HTTP)
var wininet = Process.findModuleByName('wininet.dll');
if (wininet) {
    console.log('[*] wininet.dll loaded');
    ['InternetOpenA', 'InternetOpenW', 'InternetConnectA', 'InternetConnectW',
     'HttpOpenRequestA', 'HttpOpenRequestW', 'HttpSendRequestA', 'HttpSendRequestW',
     'InternetReadFile', 'InternetCloseHandle'].forEach(function(fn) {
        var addr = null;
        wininet.enumerateExports().forEach(function(e) {
            if (e.name === fn) addr = e.address;
        });
        if (addr) {
            try {
                Interceptor.attach(addr, {
                    onEnter: function(args) {
                        var info = fn;
                        if (fn.indexOf('Connect') !== -1) {
                            try { info += ' server=' + args[1].readAnsiString() + ' port=' + args[2].toInt32(); } catch(e) {}
                        }
                        if (fn.indexOf('OpenRequest') !== -1) {
                            try { info += ' method=' + args[2].readAnsiString() + ' path=' + args[3].readAnsiString(); } catch(e) {}
                        }
                        if (fn.indexOf('SendRequest') !== -1) {
                            try { info += ' headers=' + args[1].readAnsiString(); } catch(e) {}
                        }
                        console.log('\n[HTTP] ' + info);
                    }
                });
            } catch(e) {}
        }
    });
}

// Hook RSCProject.dll 导出
var rsc = Process.findModuleByName('RSCProject.dll');
if (rsc) {
    console.log('[*] RSCProject.dll @ ' + rsc.base);
    rsc.enumerateExports().forEach(function(exp) {
        console.log('  ' + exp.name + ' @ ' + exp.address);
    });
}

// 定时检查新模块
setInterval(function() {
    Process.enumerateModules().forEach(function(m) {
        if (m.name.indexOf('FBro') !== -1 && !m._hooked) {
            m._hooked = true;
            console.log('\n[MODULE] ' + m.name + ' loaded @ ' + m.base);
            m.enumerateExports().forEach(function(exp) {
                if (exp.name.indexOf('Lic') !== -1 || exp.name.indexOf('Online') !== -1) {
                    console.log('  ' + exp.name);
                    try {
                        Interceptor.attach(exp.address, {
                            onEnter: function(args) {
                                console.log('\n[HOOK] ' + exp.name);
                                try {
                                    var s = args[0].readAnsiString();
                                    if (s) console.log('  arg: "' + s.substring(0, 80) + '"');
                                } catch(e) {}
                            },
                            onLeave: function(retval) {
                                console.log('[HOOK] ' + exp.name + ' => ' + retval);
                                retval.replace(1);
                                console.log('  ** PATCHED **');
                            }
                        });
                    } catch(e) {}
                }
            });
        }
    });
}, 1000);

console.log('\n[*] Ready.\n');
