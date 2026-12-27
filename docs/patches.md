# PlayTools 二进制补丁说明

本文件记录 `scripts/patch_playcover_playtools.py` 实际修改的内容。补丁只针对：

- **PlayCover 4.0.0-prerelease**（`CFBundleVersion = 1633`，`CFBundleShortVersionString` 仍显示 3.1.0）
- 随附的 **PlayTools 1.1.7**
- 原始 PlayTools 二进制 SHA-256：
  `87e13cc0e3e3a96e0326a23130e9fdf089285e9ed4d4f0225584823b46d24df5`

PlayCover 更新后偏移和指令可能变化，脚本会检查原始字节并拒绝未知版本。

## 文件结构

PlayTools 是一个只有 arm64 切片的 fat Mach-O，切片从文件偏移 `0x4000` 开始。
脚本里的偏移都是**文件偏移**。

## 补丁 1：`ue_fix_filename` 不再对非 UE 应用调用 `getlogin_r`

函数虚拟地址 `0x5470`，补丁覆盖文件偏移 `0x9484` 开始的 32 字节。

修改前：

```text
5484  adrp x0, ...            ; UE_PATTERN + 8
5488  add  x0, x0, #0x5f0
548c  mov  w1, #0x3f8
5490  bl   _getlogin_r        ; 无条件调用，所有 open/stat/rename 都会走
5494  adrp x8, ...
5498  ldrb w8, [x8, #0xa28]   ; ue_status
549c  cmp  w8, #1
54a0  b.ne 0x54c8
```

修改后：

```text
5484  adrp x8, ...
5488  ldrb w8, [x8, #0xa28]   ; 先读 ue_status
548c  cmp  w8, #1
5490  b.ne 0x54c8             ; 非 UE 直接返回原文件名
5494  adrp x0, ...
5498  add  x0, x0, #0x5f0
549c  mov  w1, #0x3f8
54a0  bl   _getlogin_r        ; 只有 UE 应用才调用
```

32 字节替换：

```text
原始: a01200b000c01791017f80521b080794281300b008a168391f05007141010054
补丁: 281300b008a168391f050071c1010054a01200b000c01791017f805217080794
```

这样抖音（非 Unreal Engine）不会再进入 `libsystem_c` 的 `getlogin` 互斥锁，
从而避免 APM/崩溃上报线程挂起时造成的死锁。UE 应用的行为保持不变。

## 补丁 2：禁用 open/stat/access/rename/unlink 的文件 interpose

`__DATA,__interpose` 中每一项是 16 字节：

```text
[8 字节 replacement 指针][8 字节原始函数 bind 指针]
```

原始 replacement 指向 PlayTools 的 `pt_open` / `pt_stat` / `pt_access` /
`pt_rename` / `pt_unlink`，第二个指针由 dyld 绑定到 libSystem 原函数。

补丁做法：把第二个 8 字节（bind 到 libSystem 原函数）复制到第一个 8 字节。
这样 replacement 和 replacee 都指向原函数，interpose 变成 no-op。

| 函数 | `__interpose` 虚拟地址 | 文件偏移 | 原始 replacement 前 8 字节 |
|---|---:|---:|---|
| open | `0x25a588` | `0x25e588` | `d44f000000001000` |
| stat | `0x25a598` | `0x25e598` | `3450000000001000` |
| access | `0x25a5a8` | `0x25e5a8` | `5850000000001000` |
| rename | `0x25a5b8` | `0x25e5b8` | `7c50000000001000` |
| unlink | `0x25a5c8` | `0x25e5c8` | `b050000000001000` |

保留 `pt_usleep` 和其他非文件类 hook，不做改动。

### 副作用

这五个 hook 原本也承担 Unreal Engine 的路径修复。禁用后：

- 抖音这类非 UE 应用正常
- **UE 游戏可能失去路径修复能力**

如果还要玩 UE 游戏，建议等上游修复，或为单个应用准备独立的 PlayTools 副本，
不要全局禁用。

## 为什么要改 PlayCover.app 里的副本

PlayCover 启动时会用
`PlayCover.app/Contents/Frameworks/PlayTools.framework`
覆盖用户目录的
`~/Library/Frameworks/PlayTools.framework`。

只改用户目录的副本会被覆盖，所以脚本同时修改：

1. `PlayCover.app/Contents/Frameworks/PlayTools.framework`
2. `~/Library/Frameworks/PlayTools.framework`（如果存在）

## 重新签名

修改后的框架和 PlayCover.app 必须重新签名，否则 macOS 会拒绝加载：

```bash
codesign --force --sign - /Applications/PlayCover.app/Contents/Frameworks/PlayTools.framework
codesign --force --sign - "$HOME/Library/Frameworks/PlayTools.framework"
codesign --force --sign - /Applications/PlayCover.app
codesign --verify --deep --strict --verbose=2 /Applications/PlayCover.app
```

注意：

- PlayCover.app 被改成 **ad-hoc 签名**，失去原来的 Developer ID 公证状态
- 不要给 PlayCover.app 带上原来的 `application-identifier` / team-id
  entitlements；在本次测试环境中这样签名后应用无法启动
- 脚本不会修改 macOS 系统文件、SIP 或 AMFI

## 上游参考

- PlayTools PR #258（getlogin_r 死锁 + fishhook 递归 + 其他修复，截至整理时未合并）  
  <https://github.com/PlayCover/PlayTools/pull/258>
- PlayTools PR #250（移除 Unreal Engine 路径 hook，截至整理时未合并）  
  <https://github.com/PlayCover/PlayTools/pull/250>
- PlayCover issue #1869（抖音在 PlayCover 上运行一段时间后无响应，not planned）  
  <https://github.com/PlayCover/PlayCover/issues/1869>
