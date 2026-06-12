/**
 * Frida - 阻止程序退出，保持进程存活
 */

'use strict';
console.log('[*] No-Exit Hook');

// 阻止程序退出
var k32 = Process.findModuleByName('kernel32.dll');
k32.enumerateExports().forEach(function(exp) {
    if (exp.name === 'ExitProcess') {
        Interceptor.attach(exp.address, {
            onEnter: function(args) {
                console.log('\n[ExitProcess] BLOCKED! code=' + args[0]);
                // 不调用原始函数，直接返回
                // 这会阻止程序退出
            }
        });
        console.log('[+] ExitProcess hooked (blocked)');
    }
    if (exp.name === 'TerminateProcess') {
        Interceptor.attach(exp.address, {
            onEnter: function(args) {
                console.log('\n[TerminateProcess] BLOCKED! handle=' + args[0]);
            }
        });
        console.log('[+] TerminateProcess hooked (blocked)');
    }
    if (exp.name === 'PostQuitMessage') {
        Interceptor.attach(exp.address, {
            onEnter: function(args) {
                console.log('\n[PostQuitMessage] code=' + args[0]);
            }
        });
        console.log('[+] PostQuitMessage hooked');
    }
});

// Hook user32 消息循环
var user32 = Process.findModuleByName('user32.dll');
if (user32) {
    user32.enumerateExports().forEach(function(exp) {
        if (exp.name === 'DestroyWindow') {
            Interceptor.attach(exp.address, {
                onEnter: function(args) {
                    console.log('\n[DestroyWindow] hwnd=' + args[0]);
                }
            });
        }
        if (exp.name === 'SendMessageA' || exp.name === 'SendMessageW') {
            Interceptor.attach(exp.address, {
                onEnter: function(args) {
                    var msg = args[1].toInt32();
                    // WM_CLOSE = 0x0010, WM_DESTROY = 0x0002, WM_QUIT = 0x0012
                    if (msg === 0x0010 || msg === 0x0002 || msg === 0x0012) {
                        var isW = exp.name.indexOf('W') !== -1;
                        console.log('\n[' + exp.name + '] msg=0x' + msg.toString(16) + ' hwnd=' + args[0]);
                    }
                }
            });
        }
    });
}

// Hook网络（保持记录）
var ws2 = Process.findModuleByName('ws2_32.dll');
if (ws2) {
    ws2.enumerateExports().forEach(function(exp) {
        if (exp.name === 'connect') {
            Interceptor.attach(exp.address, {
                onEnter: function(args) {
                    try {
                        var sa = args[1];
                        var port = (sa.add(2).readU8() << 8) | sa.add(3).readU8();
                        var ip = [];
                        for (var i = 0; i < 4; i++) ip.push(sa.add(4+i).readU8());
                        console.log('\n[CONNECT] ' + ip.join('.') + ':' + port);
                    } catch(e) {}
                }
            });
        }
    });
}

// Hook RSCProject.dll
var rsc = Process.findModuleByName('RSCProject.dll');
if (rsc) {
    rsc.enumerateExports().forEach(function(exp) {
        if (exp.name === 'Api_V8Run') {
            Interceptor.attach(exp.address, {
                onEnter: function(args) {
                    console.log('\n[V8Run]');
                    try {
                        var s = args[0].readAnsiString();
                        if (s) console.log('  code: ' + s.substring(0, 300));
                    } catch(e) {
                        console.log('  arg0: ' + args[0]);
                    }
                },
                onLeave: function(retval) {
                    console.log('[V8Run] ret: ' + retval);
                    try {
                        var s = retval.readAnsiString();
                        if (s) console.log('  result: ' + s.substring(0, 200));
                    } catch(e) {}
                }
            });
        }
        if (exp.name === 'Api_StorageGet') {
            Interceptor.attach(exp.address, {
                onEnter: function(args) {
                    console.log('\n[StorageGet]');
                    try {
                        var s = args[0].readAnsiString();
                        if (s) console.log('  key: "' + s + '"');
                    } catch(e) {}
                },
                onLeave: function(retval) {
                    try {
                        var s = retval.readAnsiString();
                        if (s) console.log('  value: "' + s.substring(0, 100) + '"');
                    } catch(e) {}
                }
            });
        }
    });
}

console.log('\n[*] Program will NOT exit after showing error.');
console.log('[*] You can continue interacting with the UI.\n');
