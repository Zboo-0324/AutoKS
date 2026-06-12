/**
 * Frida 自动分析脚本 - 结果保存到文件
 */

'use strict';

var fs = new File('e:/KS/tools/scan_result.txt', 'w');
function log(msg) {
    console.log(msg);
    fs.write(msg + '\n');
}

log('=== Memory Scan Results ===');
log('PID: ' + Process.id);

var main = Process.enumerateModules()[0];
log('Main: ' + main.name + ' @ ' + main.base);

// 搜索中文字符串
var terms = [
    {name: '卡密不存在', hex: '6D 53 C6 5B 0D 4E 28 57 28 57'},
    {name: '卡密', hex: '6D 53 C6 5B'},
    {name: '不存在', hex: '0D 4E 28 57 28 57'},
    {name: '验证', hex: '81 6E 8C 9A'},
    {name: '成功', hex: '10 62 9F 52'},
    {name: '失败', hex: '35 59 25 8D'},
    {name: '过期', hex: '70 8D A2 67'},
    {name: '有效', hex: '09 65 48 67'},
    {name: '无效', hex: '0D 65 48 67'},
    {name: '长度', hex: 'F6 95 7E 5E'},
    {name: '大于', hex: '35 59 66 00'},
];

log('\n=== Chinese Strings ===');
var pending = terms.length;
terms.forEach(function(t) {
    try {
        Memory.scan(main.base, main.size, t.hex, {
            onMatch: function(addr, size) {
                try {
                    var ctx = addr.readUtf16String(40);
                    log('[' + t.name + '] @ ' + addr + ': ' + (ctx || '').substring(0, 40));
                } catch(e) {
                    log('[' + t.name + '] @ ' + addr + ' (cannot read)');
                }
            },
            onComplete: function() { pending--; }
        });
    } catch(e) { pending--; }
});

// 等待扫描完成
setTimeout(function() {
    // 检查关键地址的上下文
    log('\n=== Context Check ===');
    var addrs = [
        {name: 'license1', addr: '0x5de36f'},
        {name: 'license2', addr: '0x5efb0a'},
        {name: 'card1', addr: '0xdf7362'},
        {name: 'card2', addr: '0xf2325f'},
        {name: 'rtcs', addr: '0x61c4fa'},
    ];

    addrs.forEach(function(a) {
        try {
            var p = ptr(a.addr);
            var s = p.readUtf16String(50);
            log(a.name + ' @ ' + a.addr + ': "' + (s || '') + '"');
        } catch(e) {
            try {
                var s2 = ptr(a.addr).readAnsiString(50);
                log(a.name + ' @ ' + a.addr + ' (ansi): "' + (s2 || '') + '"');
            } catch(e2) {
                log(a.name + ' @ ' + a.addr + ': cannot read');
            }
        }
    });

    // 搜索license附近的代码引用
    log('\n=== License String References ===');
    var licenseAddrs = ['0x5de36f', '0x5de38b', '0x5efb0a', '0x179a73b', '0x179d986'];
    licenseAddrs.forEach(function(addrStr) {
        try {
            var addr = ptr(addrStr);
            // 读取周围的数据
            var nearby = addr.sub(32).readByteArray(128);
            var arr = new Uint8Array(nearby);
            log('\nAround ' + addrStr + ':');
            log('  Hex: ' + Array.from(arr).map(function(b){return ('0'+b.toString(16)).slice(-2)}).join(' '));
        } catch(e) {}
    });

    // Hook recv 并记录响应
    log('\n=== Setting up recv hook ===');
    var ws2 = Process.findModuleByName('ws2_32.dll');
    if (ws2) {
        ws2.enumerateExports().forEach(function(exp) {
            if (exp.name === 'recv') {
                Interceptor.attach(exp.address, {
                    onEnter: function(args) {
                        this.buf = args[1];
                        this.maxLen = args[2].toInt32();
                    },
                    onLeave: function(retval) {
                        var len = retval.toInt32();
                        if (len > 0 && len < 1000) {
                            var data = this.buf.readByteArray(len);
                            var arr = new Uint8Array(data);
                            log('[RECV] ' + len + ' bytes: ' + Array.from(arr).map(function(b){return ('0'+b.toString(16)).slice(-2)}).join(' '));
                        }
                    }
                });
                log('[+] recv hooked');
            }
            if (exp.name === 'send') {
                Interceptor.attach(exp.address, {
                    onEnter: function(args) {
                        var len = args[2].toInt32();
                        if (len > 10 && len < 1000) {
                            var data = args[1].readByteArray(len);
                            var arr = new Uint8Array(data);
                            log('[SEND] ' + len + ' bytes: ' + Array.from(arr).map(function(b){return ('0'+b.toString(16)).slice(-2)}).join(' '));
                        }
                    }
                });
                log('[+] send hooked');
            }
        });
    }

    log('\n=== Done ===');
    log('Results saved to e:/KS/tools/scan_result.txt');
    log('Hooks active. Enter card key to capture traffic.');
    fs.flush();
}, 8000);
