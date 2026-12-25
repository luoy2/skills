# 报告契约

`massive-bug-miner` 的 HTML 报告有统一的离线模板。Cloud、Claude Code、Codex 和本机运行都使用同一套模板文件，不能根据产品、页面或运行环境另写一份外观不同的列表页。

## 两种正式报告

- **Operator 报告**是卡点表。用 `assets/operator-table.html`，由 `scripts/render_operator_report.py` 生成。每个卡点占一行，包含操作环节、卡点、影响、来源和可展开的行内视频。视频必须嵌入 HTML，报告离线打开也能播放。
- **Investigator 报告**是在同一个 Operator 报告外壳上回填调查、证据和工单草案。用 `scripts/render_review.py` 生成，不要从零写新的页面。

## 固定命令

在技能目录为 `S` 时，Operator 报告使用：

```sh
python3 "$S/scripts/render_operator_report.py" \
  --scope operator-scope.json \
  --candidate operator-findings.json \
  --view operator-table.json \
  --output operator-report.html
```

调查回填使用：

```sh
python3 "$S/scripts/render_review.py" \
  --operator operator-report.html \
  --review investigation.json \
  --output investigation-report.html
```

参数名以当前脚本的 `--help` 为准。先生成到私有暂存路径，完整播放并检查所有行后再复制到交付路径。

## 不允许的替代物

可以另做一段短摘要作为报告开头，但它只能链接到正式报告，不能替代正式报告。下面这些都不能作为最终交付：

- 只有标题、统计数字和编号列表的自制 HTML
- 没有 `reportData` 和 `videoData` 的页面
- 只放截图或外链视频、没有行内可播放证据的页面
- 把技术调查、工单状态或“通过”列混进 Operator 卡点表的页面

如果 Cloud 或其他宿主不能运行自带渲染器，保留原始记录并说明阻塞，不能降级成另一套 HTML。交付前至少检查文件能离线打开、卡点行数与审阅数据一致、每行视频可播放，调查报告仍沿用同一外壳。
