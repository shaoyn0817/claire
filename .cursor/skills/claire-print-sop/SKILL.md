---
name: claire-print-sop
description: Claire 3D print and design entry point. Use for any request about printing, 3D printing, 3MF, Bambu/拓竹, Bambu Lab H2S, the Claire workspace folder, a 项目 under Claire, a numbered print or version such as "打3.1", reprinting or continuing an earlier job, modifying or redesigning a printable part, or applying previously recorded print requirements and tone. Read this before asking the user for background.
---

# Claire print entry point

Claire 是长期项目记录，不是对话记忆。新对话先读文件，再动手。路径均相对于 **当前打开的 Claire 仓库根目录**。

## 第零步：总项目与子项目

1. `3D打印/README.md` · `3D打印/统一要求.md`
2. 当前这件活：`项目/<名>/00_项目入口.md`
3. 工作舱对照：`agent/工作舱索引.json`

## 第一步：必读（按顺序）

1. `AGENT.md`
2. `agent/用户偏好.md`
3. `agent/默认约束.md`
4. `agent/设备材料.md`
5. `agent/开场输入.md`
6. `agent/工作流程.md`
7. `agent/自检提示.md`
8. `agent/流程闸门.md`
9. `agent/项目看板.json`
10. `agent/统一入口.md`（工作台反馈由影分身处理并写回项目页）
11. `agent/沉淀规则.md`
12. 换机时读 `agent/换机与同步.md`

## 第二步：找项目

项目在 `项目/`，一件事一个文件夹。

- 用户给了项目名或版本（如 Holly对讲机罩、星星人、circle、3.1）：进入对应文件夹，读 `确认记录.md`（没有则读 `00_打印说明.md`）、`尺寸核对.md`、`参考照片/`、`打印文件/`。
- 用户只说「打 3.1」：在 `项目` 下搜名字或说明含 3.1 的文件夹。只找到一个就用它并在开头说明；多个或没有则先问。
- 新开项目：建 `项目/<名>/`，至少含 `参考照片/`、`确认记录.md`；完成后写入 `AGENT.md` 当前项目列表。

## 第三步：做事

按 `agent/工作流程.md` 与 `agent/默认约束.md`。项目内 `确认记录.md` 可覆盖默认。

## 第四步：回复与沉淀

先结论。交付后更新 `确认记录.md`、`00_打印说明.md`、`agent/项目看板.json`；全局教训写 `agent/`。  
**用户说可以/没问题/用这个版本** → 当前步通过，自动执行 `流程闸门.md` 里下一步，不重复教流程。  
**用户纠正你的错误时：当轮就把可复用规则写进 `agent/默认约束.md` 或 `工作流程.md`，不要等用户说「写到通用里」。**