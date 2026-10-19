# 已上板固件的留档

这些是2026-10-19在迁移前编译、并用于专用板44:B1:76:A4:A9:44验收的产物。路径迁移不改变二进制。当前源码继续开发后应重新构建，不自动烧录留档文件。

| 文件 | SHA256 |
|---|---|
| aitoy_hybrid_isolated.bin | 8c1b7022a2ab8f4d780a9f88de994c513809cc008f95b292ec5dfce12ea23735 |
| bootloader.bin | a391291d565d2cdfa6315cfb544eb03aa3ae8ee2354213bd5988308f61a2cd8e |
| partition-table.bin | 7f00b6c042a89b15b0cac534f82ed988caf29278ff5700b0c511eb1b5bb7c820 |

这不是完整16MB恢复镜像。应用偏移0x10000，不混用原生产OTA分区。完整原板私密备份位置见 HANDOVER.md。
