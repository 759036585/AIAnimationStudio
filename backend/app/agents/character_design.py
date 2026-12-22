"""角色设计 Agent：产出跨集复用的视觉资产与固定音色。"""
from __future__ import annotations

from sqlalchemy import select

from app.agents.base import BaseAgent, dump
from app.core.ids import char_id as gen_char_id
from app.models import Character
from app.providers import mock_content as mock
from app.providers.registry import providers
from app.prompts.skills import CHARACTER
from app.services import memory, storage
from app.services.task_engine import TaskContext

VOICE_PRESETS = ["zh_male_calm", "zh_female_cool", "zh_male_elegant", "zh_male_youth"]


class CharacterAgent(BaseAgent):
    role = "character_agent"
    skill = CHARACTER

    async def handle(self, ctx: TaskContext) -> dict:
        project = ctx.project
        existing = (await ctx.session.execute(
            select(Character).where(Character.project_id == project.id)
        )).scalars().all()
        if existing:
            ctx.log(f"已存在 {len(existing)} 个角色资产，跳过重复创建")
            return {"created": 0, "existing": [c.id for c in existing]}

        world = await memory.load_world(ctx.session, ctx.project_id)
        ctx.log("设计主要角色")
        user = self.base_prompt(ctx) + (
            f"\n【世界观】{dump(world, 2000)}\n"
            "\n请输出 JSON：{characters:[{name, role(protagonist|female_lead|antagonist|companion), "
            "profile{appearance,costume,personality,age_range}, prompt, negative_prompt, voice_hint}]}\n"
            "至少 3 个主要角色，视觉风格必须统一。"
        )
        data = await self.ask_json(ctx, user, lambda: {"characters": mock.build_characters(project)})
        chars = data.get("characters", [])
        if not chars:
            ctx.log("LLM 未返回角色，使用兜底设计")
            chars = mock.build_characters(project)

        created = []
        for i, item in enumerate(chars[:6], start=1):
            cid = gen_char_id(i)
            profile = item.get("profile", {})
            char = Character(
                id=cid, project_id=project.id, name=item.get("name", f"角色{i}"),
                role=item.get("role", "supporting"), profile=profile,
                prompt=item.get("prompt", ""), negative_prompt=item.get("negative_prompt", ""),
                voice_id=VOICE_PRESETS[i % len(VOICE_PRESETS)], status="APPROVED", locked=True,
            )
            await ctx.checkpoint()  # 生图 IO 前释放写锁（循环内每轮都要）
            img = await providers.image.generate(
                prompt=char.prompt, negative_prompt=char.negative_prompt,
                size="768x1024", out_name=f"{cid}_REF_01",
            )
            char.ref_image_uri = img.uri
            await ctx.spend("image", img.cost, f"{cid} 参考图")
            await storage.register_asset(
                ctx.session, project.id, "character", cid, "image", img.uri,
                self.role, ctx.task.id, approval_status="APPROVED",
                meta={"provider": img.provider, "model": img.model, "prompt": char.prompt[:300]},
            )
            ctx.session.add(char)
            created.append({"id": cid, "name": char.name, "role": char.role})

        project.current_stage = "characters_done"
        ctx.log(f"完成 {len(created)} 个角色资产")
        return {"created": len(created), "characters": created}


agent = CharacterAgent()
