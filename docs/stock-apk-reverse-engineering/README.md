# 荣耀 YLP-W00 系统 APK 逆向笔记

来源：2026-12-23 从平板系统提取的 `荣耀官方应用` 文件夹（MagicOS 10，Android 16 基底）。
范围：271 个文件（260 个 `.apk`/`.apks` + 11 个重复副本），其中 23 个是 0 字节。
本次细看了四个（detectrepair、mmitest、projectmenu、stylus），另外对全量 APK 的
DEX 字符串做了 `/sys`、`/proc`、`/dev` 路径扫描，并补看了 hiview、hnaps 等命中的应用。

## 结论

- **没有固件、内核模块、设备树、U-Boot、boot/分区镜像。** 对 260 个归档做条目名扫描，
  `.ko/.dtb/.dtbo/.img/.mbn/.elf/firmware` 零命中。
- **有移植参考价值的是用户态暴露的 vendor 内核接口**：sysfs/proc 节点路径、HIDL/AIDL
  服务名、校准与自检流程。这些能当写/调板级驱动时的对照表，也能用作 Linux 下的
  硬件验证清单，但不是寄存器级实现，也不替代固件本身。
- 这次看的几个 APK 都是通用 MagicOS 构建，DEX/SO 里没有 `YLP-W00`、`kaanapali`、
  `sm8850`、`MagicPad` 这类本机专属字面量。

## 值得看的

| 应用 | 版本 | 作用 | 对移植的用处 |
|---|---|---|---|
| `com.hihonor.detectrepair` | 16.0.1.250 | 硬件诊断/维修 | **高**：30 条 sysfs 路径（另有 `/proc/stat`）、20 类故障树、Honor HIDL/AIDL 服务名 |
| `com.hihonor.mmitest` | 10.0.0.1 | 工厂硬件测试 | **中高**：测试覆盖清单、校准项、本地 `/dev` 节点 |
| `com.hihonor.android.projectmenu` | 10.0.1.1 | 工程菜单 | **中**：工厂模式入口、OEM 解锁状态读取、MMI 入口、`projectmenu_jni` |
| `com.hihonor.hiview` | 17.0.0.805 | 系统信息采集 | **中**：`/proc/bootdevice/product_name`、`/proc/ddr_info`、`sensorhub_dump` 等 |
| `com.hihonor.android.hnaps` | 10.0.0.54 | 显示/场景 | **中低**：`fb0/lcd_model`、`lcd_fps_scence` 等 |
| `com.hihonor.featurelayer.sharedfeature.stylus` | 13.1.0.100 | Stylus Service | **低（对驱动）**：实际是搜狗手写输入引擎，不是触控笔协议栈 |

其他带节点路径的应用（systemui、iaware、game.kitserver、wpslauncher、android.clone、
android.chr 等）汇总在 [电源/GPU/显示节点.md](power-gpu-sysfs.md)。

## 分文档

- [detectrepair.md](detectrepair.md)：硬件诊断应用里的节点路径、HIDL/AIDL 服务、故障树
- [mmitest-projectmenu.md](mmitest-projectmenu.md)：工厂测试与工程菜单
- [stylus.md](stylus.md)：触控笔服务包的纠正结论
- [power-gpu-sysfs.md](power-gpu-sysfs.md)：其他应用里的电源/GPU/显示节点
- [zero-byte-files.txt](zero-byte-files.txt)：0 字节文件清单
- [tools/dex_strings.py](tools/dex_strings.py)：从 DEX 提取字符串池的小脚本

## 复现

```sh
# 包信息
aapt dump badging com.hihonor.detectrepair_v16.0.1.250.apk | head

# 解包（本机没有 unzip，用 Python 的 zipfile）
python3 -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" \
  com.hihonor.detectrepair_v16.0.1.250.apk /tmp/detectrepair

# DEX 字符串池（本仓库 tools/dex_strings.py）
python3 tools/dex_strings.py /tmp/detectrepair/classes*.dex > /tmp/detectrepair-strings.txt
grep -E '^/(sys|proc|dev)/' /tmp/detectrepair-strings.txt | sort -u

# 本地库里的接口名
strings -a lib/arm64-v8a/*.so | grep -iE 'vendor\.honor\.hardware|ISensors|ITouchscreen'
```

被细看的 APK 摘要（SHA-256 / 字节数 / 文件名）：

```text
f8e5859e0fca1d5763a811d17b3176ab954ed4814c7f1a3c72a2028bd73f64f0  49420985  com.hihonor.detectrepair_v16.0.1.250.apk
ab7acf3f44c3d30c96b0a53d8ad49601694b2cc8f0e12c389ee29379d4cbb664  5826741  com.hihonor.mmitest_v10.0.0.1.apk
007451135796c07f3c3f87dce4bf8ef19487f06ac2ea188eae93ff4f6c93d170  2207610  com.hihonor.android.projectmenu_v10.0.1.1.apk
fd8f1833781f50a866ee0ee26be604f5697c7e22dc6f2e83772608d818933ac7  90012250  com.hihonor.featurelayer.sharedfeature.stylus_v13.1.0.100.apk
7044bee2a4af50389607cb7ca8bf642946051f45aa6875fef775fe6858f7356f  2774458  com.hihonor.hiview_v17.0.0.805.apk
6388d529a953505496e5bd5e82696b63e844f48055fca244ab56ddacb1f85e15  259822  com.hihonor.android.hnaps_v10.0.0.54.apk
```

## 边界

这些是字符串级证据（DEX 字符串池 + 原生库字符串 + assets XML），没有做控制流反编译；
有些路径可能是运行时拼出来的，没出现在字符串池里。它们证明的是 **Android 用户态会去读这些
节点**，并不证明该节点的具体语义、权限或本机当前内核是否真的导出了它。需要上机时用
`ls`/`cat` 复核。
