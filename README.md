# OnePlus Pad 2 Pro（macOS）上 PlayCover + 修改版抖音的修复记录

本仓库记录在 **OnePlus Pad 2 Pro 刷 macOS** 的环境下，用 PlayCover 4.0
运行带注入插件的修改版抖音时遇到的问题和修复方法。

系统安装项目：<https://github.com/yzddmr6/onepluspad-2pro-macos>

> 这是非 Apple 硬件上的非官方 macOS 环境，PlayCover 官方只支持 Apple Silicon
> Mac。本文的做法只在这台设备上验证过，其他环境请自行判断风险。
>
> 本仓库**不包含** IPA、PlayCover.app、PlayTools 二进制或任何 Apple/抖音
> 的专有文件。只提供说明和脚本。请使用你自己合法拥有的 App。

## 适用环境

| 项目 | 本次验证值 |
|---|---|
| 设备 | OnePlus Pad 2 Pro（运行 macOS，arm64） |
| 系统 | macOS 27.3.1（26C91），系统报告机型 `Mac17,11` |
| PlayCover | 4.0.0-prerelease，`CFBundleVersion = 1633` |
| PlayTools | 1.1.7（随 PlayCover 4.0.0-prerelease 附带） |
| 抖音 | 修改版 IPA（带第三方注入插件），Bundle ID `com.ss.iphone.ugc.Aweme` |
| UI 缩放 | 100%（`iOSMacScaleFactor = 1.0`） |

> **关于修改版抖音 IPA**：本仓库不包含、也不要求使用某个特定版本或来源的 IPA。
> 如果你使用的修改版 IPA 在 `Payload/Aweme.app/Frameworks/` 里带有
> `DouyinHelper.dylib`，**不要安装这个插件**：它会在启动时因为调用 macOS
> UIKit 不存在的 `-[UITouch processInfo]` 而闪退。导入前删掉它，或者导入后
> 用脚本移除即可；其他插件可以保留，具体以你的 IPA 内容为准。

PlayCover 4.0.0-prerelease 的 `CFBundleShortVersionString` 仍然写着
`3.1.0`，这是上游没有更新版本号；请以 `CFBundleVersion = 1633` 识别。

PlayCover 4.0.0-prerelease 官方 DMG SHA-256：

```text
54e01381205ed7de05f8316ca229eab39ab8f6202b0dda4de07e98396e64d79e
```

## 问题与修复一览

| 现象 | 原因 | 修复 |
|---|---|---|
| 导入后点启动立即闪退 | IPA 里的 `DouyinHelper.dylib` 在初始化时调用 `-[UITouch processInfo]`，这是 iOS 私有 API，macOS 的 UIKit 没有 | 从已安装的 App 中移除 `DouyinHelper.dylib`，重新签名 |
| 启动后过一会儿整个窗口卡死，点击无效 | PlayTools 的 `getlogin_r` 死锁，以及文件 interpose 与抖音 fishhook 的递归 | 给 PlayTools 打两个二进制补丁，重新签名 PlayCover |
| 画面右侧有白色空白带、内容没有铺满窗口 | 分辨率是“自动（固定 1696×1200）”，窗口被拉成 1040×959 后画面不跟随 | 把 PlayCover 分辨率改为 Resizable（`resolution = 6`），长宽比 Free |
| 调整“分辨率缩放”到 2.0，界面还是很小 | `customScaler` 只控制内部渲染清晰度，不控制控件大小 | 设置 Catalyst 的 `iOSMacScaleFactor = 1.0`（100%，默认约 0.77） |
| 想让抖音通知接入 macOS 通知中心 | PlayCover 的 ad-hoc 签名没有 `aps-environment`，iOS 的 P12/描述文件不适用于 Mac Catalyst；远程推送令牌也无法对应抖音服务器 | 未解决，见下文 |

## 快速开始

所有脚本都在 `scripts/` 下。**执行前先退出 PlayCover 和抖音**。

### 1. 安装 PlayCover 4.0.0-prerelease

从官方 Release 下载并安装：

<https://github.com/PlayCover/PlayCover/releases/tag/4.0.0-prerelease>

校验 DMG 的 SHA-256 后安装到 `/Applications/PlayCover.app`。

### 2. 修补 PlayTools

```bash
cd onepluspad2pro-macos-playcover-douyin
python3 scripts/patch_playcover_playtools.py
```

如果 `/Applications/PlayCover.app` 对当前用户不可写：

```bash
sudo python3 scripts/patch_playcover_playtools.py
```

脚本会：

- 检查 PlayCover build 必须是 1633、PlayTools 必须是 1.1.7
- 检查原始字节，拒绝未知版本
- 备份 `PlayCover.app` 和用户目录的 PlayTools
- 修改内嵌的 PlayTools，并同步修改 `~/Library/Frameworks/PlayTools.framework`
- 重新 ad-hoc 签名并验证

### 3. 处理抖音 IPA

两种方式任选其一。

**方式 A：导入前清理 IPA（推荐，省一次重签）**

```bash
python3 scripts/clean_douyin_ipa.py \
  "/path/to/your-modified-douyin.ipa" \
  "/path/to/your-modified-douyin-cleaned.ipa"
```

然后把生成的 `_cleaned.ipa` 拖进 PlayCover 导入。

**方式 B：先导入原始 IPA，再移除插件**

导入原始 IPA 后，先退出 PlayCover，再执行：

```bash
./scripts/fix_douyin_after_import.sh
```

脚本会把 `DouyinHelper.dylib` 移到备份目录，然后重新签名已安装的 App。
以后如果再次导入原始 IPA，需要再次执行。

### 4. 应用 PlayCover 窗口设置

```bash
python3 scripts/apply_playcover_settings.py
```

会设置：

- `resolution = 6`（Resizable）
- `resizableAspectRatioType = 0`（Free）
- `customScaler = 2.0`（清晰度，不是 UI 大小）
- `windowWidth = 1920`、`windowHeight = 1080`

中文界面里 Resizable 选项可能显示成原始 key
`settings.picker.adaptiveRes.6`，这是 PlayCover 缺少翻译。

### 5. 调整内部 UI 缩放

```bash
./scripts/set_douyin_ui_scale.sh 1.0
```

会写入抖音的偏好设置：

- `iOSMacScaleFactor = 1.0`
- 删除 `UINSLastUsedWindowScaleFactor`

然后从 PlayCover 重新启动抖音。

常用档位：`1.0`（100%，本次最终采用）、`1.15`、`1.25`、`1.5`。
数值越大控件越大；过大可能导致布局溢出。`1.25` 是小数倍，部分文字可能发虚；
`1.5` 在本次体验中偏大。推荐先用 `1.0`。

### 6. 启动并验证

启动 PlayCover 和抖音。抖音窗口应该：

- 可以用鼠标拖动边缘调整大小
- 内容填满窗口，没有右侧白条
- 控件比默认 Catalyst 77% 明显大

```bash
./scripts/status.sh
```

可查看当前 build、PlayTools 哈希、插件是否存在、窗口设置和 UI 缩放值。

## 详细说明

### 1. 为什么删除 `DouyinHelper.dylib`

崩溃报告中的异常：

```text
NSInvalidArgumentException
-[UITouch processInfo]: unrecognized selector sent to instance
```

调用栈落在 `DouyinHelper.dylib` 的初始化代码里，包含 KIF 的
`_kif_IOHIDEventWithTouches` 符号。它使用了 iOS 私有的 `UITouch` 方法，
而 PlayCover 运行的是 macOS 的 Catalyst UIKit，没有这个方法。

主程序 `Aweme` 并没有直接链接 `DouyinHelper.dylib`；它是 `LoadControl.dylib`
扫描 `Frameworks` 后动态加载的。因此从 App 包里移除该 dylib 即可。

移除后其他注入插件可以继续保留（具体以你的 IPA 为准）。注意：
`DouyinHelper` 本身是一个功能插件，删掉后它的功能就没有了。如果你需要它的
功能，这个方案不适用。

### 2. 为什么 PlayTools 要打两个补丁

PlayCover 通过 PlayTools 拦截 iOS 的文件函数。抖音运行时又会用 fishhook
重绑这些函数，导致：

1. 每次 `open/stat/access/rename/unlink` 都调用 `getlogin_r`，在 APM/崩溃
   上报线程挂起时发生锁死；
2. fishhook 与 `DYLD_INTERPOSE` 互相递归，界面停止刷新。

官方修复 PR 尚未合并，所以本地对 PlayTools 做了两个补丁：

- 非 UE 应用不再调用 `getlogin_r`
- 禁用 `open/stat/access/rename/unlink` 的 interpose

详细的偏移、原始字节和副作用见 [docs/patches.md](docs/patches.md)。

**副作用**：禁用文件 hook 会让 Unreal Engine 应用失去路径修复。只跑抖音的
用户可以接受；如果你还要玩 UE 游戏，建议等上游修复，或只给抖音使用独立的
PlayTools 副本。

### 3. 窗口自适应

之前的设置是“自动（基于显示器分辨率）”，内部分辨率固定为 1696×1200，
窗口却被拉成 1040×959，所以右侧出现约 10% 宽度的纯白空白带。

把分辨率改成 Resizable 后，PlayTools 会让 `UIScreen.bounds` 跟随实际窗口，
内容就会铺满窗口。窗口本身仍可自由拖动。

### 4. UI 放大不是“分辨率缩放”

PlayCover 的 `customScaler` 会改变 `nativeScale` 和 `scale`，让内部渲染更
清晰，但 UIKit 布局仍然按点计算，所以控件大小不变。把它调到 2.0 只会让截图
更清晰（本次测试中截图体积从约 2.5MB 增加到约 5MB），不会放大 UI。

真正控制 UI 大小的是 macOS Catalyst 的 `iOSMacScaleFactor`，系统默认约
0.77。把它设为 1.0（100%）后，控件比默认大约 30%，窗口仍然可缩放。
`1.25`/`1.5` 可以继续放大，但 `1.25` 是小数倍，部分图层可能发虚；
`1.5` 在本次体验中偏大。最终采用 `1.0`。

这个设置目前不在 PlayCover 4.0.0-prerelease 的界面里；对应上游 PR：

- <https://github.com/PlayCover/PlayCover/pull/2292>
- <https://github.com/PlayCover/PlayTools/pull/260>

### 5. 通知推送

这个方案**没有解决**抖音通知接入 macOS 通知中心的问题，原因如下：

- PlayCover 里的抖音是 ad-hoc 签名，当前签名没有 `aps-environment`
- PlayTools 里虽然保存了原始 iOS entitlements（含 `aps-environment`），
  但实际运行签名使用的是 PlayCover 的沙盒权限
- iPhone/iPad 的 P12 和 iOS 描述文件不适用于 Mac Catalyst；Mac Catalyst
  需要 macOS 平台的描述文件和同一 App ID 的推送权限
- `com.ss.iphone.ugc.Aweme` 属于字节跳动，个人开发者无法为它申请 Mac
  推送描述文件；即使强行签名，抖音服务器也不会向新的令牌发消息
- 这台设备是非 Apple 硬件，iPhone 镜像依赖 Apple 芯片/T2 和安全飞地，
  通常无法使用

本地通知（App 自己调用 `UNUserNotificationCenter` 发出的通知）理论上可能
在 App 运行时出现，但抖音的消息提醒主要是 APNs 远程推送，不能用这种方式
替代。

## 回滚

### PlayCover

脚本的备份在：

```text
~/Documents/PlayCover-PlayTools-backup/<时间戳>/
  PlayCover.app
  PlayTools.framework
```

恢复：

```bash
# 先退出 PlayCover 和抖音
rm -rf /Applications/PlayCover.app
cp -R ~/Documents/PlayCover-PlayTools-backup/<时间戳>/PlayCover.app /Applications/PlayCover.app
rm -rf ~/Library/Frameworks/PlayTools.framework
cp -R ~/Documents/PlayCover-PlayTools-backup/<时间戳>/PlayTools.framework \
  ~/Library/Frameworks/PlayTools.framework
```

也可以直接重新安装官方 PlayCover 4.0.0-prerelease。

### 抖音

`DouyinHelper.dylib` 的备份在：

```text
~/Documents/PlayCover-Douyin-backup/<时间戳>/DouyinHelper.dylib
```

或者重新导入原始 IPA（会把 `DouyinHelper.dylib` 带回来）。

### UI 缩放

```bash
defaults delete "$HOME/Library/Containers/com.ss.iphone.ugc.Aweme/Data/Library/Preferences/com.ss.iphone.ugc.Aweme.plist" iOSMacScaleFactor
defaults delete "$HOME/Library/Containers/com.ss.iphone.ugc.Aweme/Data/Library/Preferences/com.ss.iphone.ugc.Aweme.plist" UINSLastUsedWindowScaleFactor
```

然后重启抖音，恢复系统默认约 77%。

## 已知限制和风险

- **PlayCover 更新会覆盖 PlayTools 补丁**，也会覆盖 ad-hoc 签名。更新后需要
  重新检查版本并运行脚本。
- **PlayCover.app 变成 ad-hoc 签名**，失去原 Developer ID 公证。首次启动
  如果被 Gatekeeper 拦截，需要在“系统设置 → 隐私与安全性”中放行。
- **禁用文件 hook 会影响 UE 游戏**。
- `customScaler = 2.0` 会增加渲染负载；如果设备发热或掉帧，可以降到 1.0。
- UI 缩放使用未合并 PR 的偏好键，不是官方稳定 API；PlayCover 更新后可能
  需要重新设置。数值过大可能导致界面溢出。
- 修改版 IPA 和注入插件属于第三方代码，存在账号风控、隐私和恶意代码风险。
  本次分析还发现 `LoadControl.dylib` 内嵌了一段面向 AI 崩溃分析的提示文本，
  不要把它当作可信指令。请只使用自己合法拥有的 App，不要公开分发 IPA。
- 本文不涉及 Apple 系统文件、SIP 或 AMFI 的修改。

## 上游参考

- OnePlus Pad 2 Pro macOS 项目：<https://github.com/yzddmr6/onepluspad-2pro-macos>
- PlayCover：<https://github.com/PlayCover/PlayCover>
- PlayCover 4.0.0-prerelease：<https://github.com/PlayCover/PlayCover/releases/tag/4.0.0-prerelease>
- PlayTools：<https://github.com/PlayCover/PlayTools>
- PlayTools PR #258（getlogin_r 死锁 / fishhook 递归）：<https://github.com/PlayCover/PlayTools/pull/258>
- PlayTools PR #250（移除 UE 路径 hook）：<https://github.com/PlayCover/PlayTools/pull/250>
- PlayCover PR #2292（Catalyst UI Scale 选择器）：<https://github.com/PlayCover/PlayCover/pull/2292>
- PlayTools PR #260（iOSMacScaleFactor 覆盖）：<https://github.com/PlayCover/PlayTools/pull/260>
- PlayCover issue #1869（抖音崩溃，not planned）：<https://github.com/PlayCover/PlayCover/issues/1869>
