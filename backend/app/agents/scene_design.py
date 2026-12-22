"""场景设计 Agent：产出跨集复用的场景资产。"""
from __future__ import annotations

from sqlalchemy import select

from app.agents.base import BaseAgent, dump
from app.core.ids import scene_id as gen_scene_id
from app.models import Scene
from app.providers import mock_content as mock
from app.providers.registry import providers
from app.prompts.skills import SCENE
from app.services import memory, storage
from app.services.task_engine import TaskContext


class SceneAgent(BaseAgent):
    role = "scene_agent"
    skill = SCENE

    async def handle(self, ctx: TaskContext) -> dict:
        project = ctx.project
        existing = (await ctx.session.execute(
            select(Scene).where(Scene.project_id == project.id)
        )).scalars().all()
        if existing:
            ctx.log(f"已存在 {len(existing)} 个场景资产，跳过重复创建")
            return {"created": 0, "existing": [s.id for s in existing]}

        world = await memory.load_world(ctx.session, ctx.project_id)
        chars = await memory.load_characters(ctx.session, ctx.project_id)
        ctx.log("设计高频复用场景")
        user = self.base_prompt(ctx) + (
            f"\n【世界观】{dump(world, 1500)}\n【角色风格】{dump(chars[:2], 800)}\n"
            "\n请输出 JSON：{scenes:[{name, description, lighting, prompt, props[]}]}\n"
            "至少 3 个高频场景，风格需与角色风格匹配。"
        )
        data = await self.ask_json(ctx, user, lambda: {"scenes": mock.build_scenes(project, 5)})
        scenes = data.get("scenes", []) or mock.build_scenes(project, 5)

        created = []
        for i, item in enumerate(scenes[:8], start=1):
            sid = gen_scene_id(i)
            scene = Scene(
                id=sid, project_id=project.id, name=item.get("name", f"场景{i}"),
                description=item.get("description", ""), prompt=item.get("prompt", ""),
                lighting=item.get("lighting", ""), props=item.get("props", []), status="APPROVED",
            )
            await ctx.checkpoint()  # 生图 IO 前释放写锁（循环内每轮都要）
            img = await providers.image.generate(
                prompt=scene.prompt, negative_prompt="人物, 文字", size="1280x720",
                out_name=f"{sid}_REF_01",
            )
            scene.ref_image_uri = img.uri
            await ctx.spend("image", img.cost, f"{sid} 参考图")
            await storage.register_asset(
                ctx.session, project.id, "scene", sid, "image", img.uri,
                self.role, ctx.task.id, approval_status="APPROVED",
                meta={"provider": img.provider, "model": img.model},
            )
            ctx.session.add(scene)
            created.append({"id": sid, "name": scene.name})

        project.current_stage = "scenes_done"
        ctx.log(f"完成 {len(created)} 个场景资产")
        return {"created": len(created), "scenes": created}


agent = SceneAgent()
