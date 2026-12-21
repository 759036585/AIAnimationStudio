"""Mock 内容工厂：在没有任何外部 API Key 的情况下，产出结构完整、前后自洽的中文内容。

Mock 只是为了让「流水线 / 审核 / 成本 / 资产」先跑通；
接入真实 LLM 后，同一套 Agent 与 Schema 直接复用，无需改动业务代码。
"""
from __future__ import annotations

import random
from typing import Any

SURNAMES = ["林", "苏", "墨", "沈", "叶", "陆", "顾", "江", "白", "楚"]
GIVEN_M = ["越", "寒", "尘", "澈", "夜"]
GIVEN_F = ["璃", "雪", "汐", "岚", "霜"]

SHOT_TYPES = ["wide", "medium", "close_up", "over_shoulder", "extreme_close_up", "full"]
MOVES = ["static", "slow_push_in", "pan_left", "pan_right", "dolly_out", "handheld", "crane_up"]
TRANSITIONS = ["cut", "dissolve", "match_cut", "fade_to_black"]
EMOTIONS = ["平静", "警觉", "愤怒", "悲伤", "震惊", "温柔", "决绝"]

SCENE_TEMPLATES = [
    ("主城长街", "夜晚的青石长街，两侧挂满灯笼，人潮涌动", "暖色调，灯笼暖光与环境冷光对比", ["灯笼", "糖人摊", "车马"]),
    ("主角居所", "简朴木质小院，屋檐下挂着风铃", "清晨柔光，体积光", ["旧剑", "风铃", "木桌"]),
    ("秘境森林", "雾气弥漫的巨树森林，地面布满发光苔藓", "蓝绿色冷光，雾气散射", ["发光苔藓", "残破石碑", "藤蔓"]),
    ("议事大殿", "高耸穹顶的石质大殿，火盆环绕", "暖橙火光，强烈明暗对比", ["王座", "火盆", "浮雕"]),
    ("荒原战场", "破碎的大地与翻涌的暗红云层", "阴郁低饱和，闪电补光", ["断旗", "残剑", "碎石"]),
    ("悬崖云海", "陡峭悬崖，脚下云海翻涌", "逆光剪影，金色晨光", ["古树", "锁链", "云海"]),
]


def _rng(*parts: Any) -> random.Random:
    return random.Random("|".join(str(p) for p in parts))


def _name_pool(project_id: str) -> dict[str, str]:
    r = _rng("names", project_id)
    return {
        "protagonist": r.choice(SURNAMES) + r.choice(GIVEN_M),
        "antagonist": r.choice(SURNAMES) + r.choice(GIVEN_M),
        "female_lead": r.choice(SURNAMES) + r.choice(GIVEN_F),
        "companion": r.choice(SURNAMES) + r.choice(GIVEN_M),
    }


# --------------------------------------------------------------------------- 世界观
def build_world_bible(project: Any, characters: list[dict] | None = None) -> dict:
    names = _name_pool(project.id)
    return {
        "title": project.name,
        "logline": project.logline or f"在一个{project.genre}世界里，少年为追寻真相踏上逆天之路。",
        "era": "灵气复苏后的第七百年",
        "geography": [
            {"id": "REG_001", "name": "东荒主城", "desc": "人口最多的人类聚居地，势力交错"},
            {"id": "REG_002", "name": "无光秘境", "desc": "被封印的上古遗迹，灵压极强"},
            {"id": "REG_003", "name": "苍骨荒原", "desc": "终年战乱之地，法则紊乱"},
        ],
        "rules": [
            {"id": "RULE_001", "desc": "灵脉可被抽取，但过度抽取会反噬宿主", "locked": True},
            {"id": "RULE_002", "desc": "契约一旦订立不可单方面撕毁", "locked": True},
            {"id": "RULE_003", "desc": "秘境每逢月蚀之日门户开启", "locked": False},
        ],
        "power_system": {
            "name": "灵枢体系",
            "levels": ["引气", "凝脉", "开窍", "化境", "归元", "破虚"],
            "limit": "每次越级动用灵枢都会留下永久裂痕",
        },
        "history": [
            {"year": "灵历前 50", "event": "上古宗族一夜覆灭，灵枢断绝"},
            {"year": "灵历 300", "event": "第一代守陵人建立东荒主城"},
        ],
        "themes": ["成长与代价", "信任与背叛", "父辈的谎言"],
        "protagonist": names["protagonist"],
        "characters_seed": characters or [],
    }


# --------------------------------------------------------------------------- 50 集大纲
def build_outline(project: Any, count: int) -> list[dict]:
    names = _name_pool(project.id)
    hero, villain, f_lead, mate = (
        names["protagonist"], names["antagonist"], names["female_lead"], names["companion"],
    )
    arcs = [
        ("序章：无名少年", "主角意外卷入灵枢争夺，身份被识破"),
        ("觉醒：第一次逆袭", "在绝境中首次越级动用灵枢"),
        ("暗涌：盟友的真面目", "亲密伙伴被反派策反"),
        ("裂痕：父辈的谎言", "主角发现父亲之死另有隐情"),
        ("决战：以身为引", "主角与反派在荒原正面交锋"),
    ]
    episodes: list[dict] = []
    for i in range(1, count + 1):
        r = _rng("outline", project.id, i)
        arc = arcs[min((i - 1) * len(arcs) // max(count, 1), len(arcs) - 1)]
        ep = f"EP{i:03d}"
        episodes.append({
            "episode_id": ep,
            "episode_title": f"第{i}集 · {arc[0]}",
            "core_conflict": f"{hero}与{villain}围绕第{i}枚灵枢残片展开争夺。",
            "opening_hook": f"开场：一具倒在血泊中的守陵人，手中紧握着刻有{i}号的残片。",
            "main_plot": f"{hero}在{f_lead}的协助下追踪残片线索，途中遭遇{villain}布置的伏兵。{arc[1]}。",
            "character_development": f"{hero}逐渐意识到力量背后的代价；{f_lead}开始动摇对宗族的忠诚。",
            "climax": f"灵枢共鸣引发异象，{hero}在一击之间扭转局势。",
            "ending_hook": f"黑屏后一句独白：「你以为你救的是他？」",
            "foreshadowing": ["残片背面的刻痕与父亲的剑柄一致"],
            "continuity_constraints": [
                f"{hero}此时仍不知道父亲之死的真相",
                f"{mate}尚未暴露真实立场",
                "灵枢体系等级不得跳级",
            ],
        })
    return episodes


# --------------------------------------------------------------------------- 角色
def build_characters(project: Any) -> list[dict]:
    names = _name_pool(project.id)
    specs = [
        ("protagonist", names["protagonist"], "男主", "黑发，身形清瘦但肩背挺直，左眼下方有一道旧疤", "深灰立领短衣，右腕缠着褪色的红绳", "沉稳寡言，遇事冷静，重承诺"),
        ("female_lead", names["female_lead"], "女主", "银白长发，眼尾微挑，耳后有一枚月牙形印记", "月白长裙配玄色腰封，腰侧挂玉铃", "外冷内热，对宗族规矩既服从又质疑"),
        ("antagonist", names["antagonist"], "反派", "墨色长发束高，面容俊美，右眼覆着半张银面", "黑金纹样长袍，披风内衬暗红", "优雅克制，语速缓慢，从不亲自出手"),
        ("companion", names["companion"], "伙伴", "少年身形，圆脸，笑起来有虎牙", "土黄色短打，背着过大的药箱", "话多乐观，实则精明，擅长化解危机"),
    ]
    out = []
    for idx, (role, name, title, look, costume, personality) in enumerate(specs, start=1):
        out.append({
            "character_id": None,  # 由 Agent 统一分配
            "name": name,
            "role": role,
            "title": title,
            "profile": {
                "appearance": look,
                "costume": costume,
                "personality": personality,
                "age_range": "17-25",
                "style": project.visual_style,
            },
            "prompt": (
                f"{look}。{costume}。3D animation character, {project.visual_style}, "
                "full body reference sheet, consistent facial features, neutral expression, studio lighting"
            ),
            "negative_prompt": "写实照片, 多余人手, 变形脸部, 低清晰度, 文字水印",
        })
    return out


# --------------------------------------------------------------------------- 场景
def build_scenes(project: Any, count: int = 5) -> list[dict]:
    out = []
    for i, (name, desc, light, props) in enumerate(SCENE_TEMPLATES[:count], start=1):
        out.append({
            "name": name,
            "description": desc,
            "lighting": light,
            "props": props,
            "prompt": f"{desc}。{light}。3D animation environment, {project.visual_style}, cinematic, no characters",
            "reusable": True,
        })
    return out


# --------------------------------------------------------------------------- 单集剧本
def build_script(project: Any, episode: dict, characters: list[dict], scenes: list[dict],
                 prev_state: dict | None, feedback: dict | None = None) -> dict:
    r = _rng("script", project.id, episode["episode_id"], (feedback or {}).get("attempt", 0))
    by_role = {c.get("role", "supporting"): c for c in characters} if characters else {}
    hero = by_role.get("protagonist", {}).get("name", "主角")
    f_lead = by_role.get("female_lead", {}).get("name", "女主")
    villain = by_role.get("antagonist", {}).get("name", "反派")
    hero_id = by_role.get("protagonist", {}).get("id", "")
    f_id = by_role.get("female_lead", {}).get("id", "")
    v_id = by_role.get("antagonist", {}).get("id", "")

    s1_id = scenes[0]["id"] if len(scenes) > 0 else ""
    s2_id = scenes[1]["id"] if len(scenes) > 1 else s1_id
    s3_id = scenes[2]["id"] if len(scenes) > 2 else s1_id

    prev_note = ""
    if prev_state:
        hooks = prev_state.get("unresolved_hooks") or []
        if hooks:
            prev_note = f"（承接上集伏笔：{hooks[0]}）"

    blocks = [
        (20, s1_id, "对抗", [
            (hero, f"{prev_note}残片在这里。{villain}的人不会善罢甘休。", "警觉"),
        ]),
        (50, s2_id, "推进", [
            (f_lead, "你确定要走到这一步吗？一旦开始，就没有退路。", "担忧"),
            (hero, "我从来就没有退路。", "平静"),
        ]),
        (60, s3_id, "升级", [
            (villain, "你父亲当年也说过同样的话。", "玩味"),
            (hero, "不许你提他！", "愤怒"),
        ]),
        (35, s3_id, "高潮", [
            (hero, "灵枢——开！", "决绝"),
        ]),
        (15, s2_id, "收束", [
            (f_lead, "刚才那一击……不是你的力量。", "震惊"),
        ]),
    ]

    scene_map = {s1_id: "主城长街", s2_id: "主角居所", s3_id: "无光秘境"}
    scene_out = []
    for idx, (dur, sid, note, lines) in enumerate(blocks, start=1):
        chars = []
        if any(speaker == hero for speaker, _, _ in lines):
            chars.append(hero_id)
        if any(speaker == f_lead for speaker, _, _ in lines):
            chars.append(f_id)
        if any(speaker == villain for speaker, _, _ in lines):
            chars.append(v_id)
        scene_out.append({
            "scene_id": f"{episode['episode_id']}_SC{idx:02d}",
            "asset_scene_id": sid,
            "location": scene_map.get(sid, "主城长街"),
            "time": "夜" if idx % 2 else "昏",
            "characters": [c for c in chars if c],
            "character_names": sorted({ln[0] for ln in lines}),
            "actions": f"{note}：{lines[0][0]}在场景中展开关键行动，镜头跟随其手势与呼吸节奏。",
            "dialogue": [{"speaker": sp, "line": tx, "emotion": em} for sp, tx, em in lines],
            "emotion": lines[0][2],
            "duration": dur,
            "shot_suggestion": r.choice(["广角建立 → 中景推进 → 特写", "中景开场 → 过肩对话 → 特写收尾"]),
            "audio_suggestion": "低频环境音 + 紧张的弦乐渐强" if note in ("升级", "高潮") else "风声与远处人声",
        })
    return {"scenes": scene_out, "summary": episode.get("main_plot", ""), "total_duration": sum(b[0] for b in blocks)}


# --------------------------------------------------------------------------- 分镜
def build_storyboard(project: Any, episode: dict, script: dict, shots_target: int,
                     characters: list[dict], scenes: list[dict]) -> list[dict]:
    total = episode.get("duration_target", project.episode_duration or 180)
    scene_by_id = {s["id"]: s for s in scenes}
    char_by_id = {c["id"]: c for c in characters}
    scene_list = script.get("scenes", [])
    shots: list[dict] = []

    # 按场景时长比例分配镜头数，保证总时长 ≈ 目标时长
    weights = [max(s.get("duration", 10), 5) for s in scene_list] or [1]
    alloc = [max(1, round(shots_target * w / sum(weights))) for w in weights]
    while sum(alloc) > shots_target and max(alloc) > 1:
        alloc[alloc.index(max(alloc))] -= 1
    while sum(alloc) < shots_target:
        alloc[alloc.index(min(alloc))] += 1

    r = _rng("storyboard", project.id, episode["episode_id"])
    idx = 0
    for scene, n in zip(scene_list, alloc):
        asset_scene_id = scene.get("asset_scene_id", "")
        scene_obj = scene_by_id.get(asset_scene_id, {})
        lines = scene.get("dialogue", []) or [{"speaker": "", "line": "", "emotion": ""}]
        per_dur = scene.get("duration", 30) / n
        for k in range(n):
            idx += 1
            line = lines[k % len(lines)]
            speaker_name = line.get("speaker", "")
            speaker_id = next((c["id"] for c in characters if c.get("name") == speaker_name), "")
            shot_type = SHOT_TYPES[k % len(SHOT_TYPES)] if n > 1 else "medium"
            move = MOVES[idx % len(MOVES)]
            action = scene.get("actions", "")
            if k == 0:
                action = f"建立镜头：{scene.get('location', '')}全貌，人物进入画面"
            elif k == n - 1:
                action = f"收束镜头：{speaker_name or '人物'}的神情特写，情绪定格在「{line.get('emotion', '平静')}」"
            shots.append({
                "shot_id": f"{episode['episode_id']}_SHOT_{idx:03d}",
                "episode_id": episode["episode_id"],
                "scene_id": asset_scene_id,
                "character_ids": scene.get("characters", []),
                "duration": round(per_dur, 2),
                "shot_type": shot_type,
                "camera_movement": move,
                "action": action,
                "dialogue": line.get("line", ""),
                "speaker": speaker_id,
                "emotion": line.get("emotion", "平静"),
                "visual_prompt": _visual_prompt(project, scene_obj, action, scene, char_by_id),
                "audio_cue": scene.get("audio_suggestion", "") if k == 0 else "对白 + 轻环境音",
                "transition": TRANSITIONS[idx % len(TRANSITIONS)],
                "reference_assets": _refs(scene_obj, scene, char_by_id),
            })

    # 单镜头时长限制在 2~12s，多出的时长均摊到其他镜头
    for shift in range(4):
        overflow = 0.0
        for s in shots:
            if s["duration"] > 12:
                overflow += s["duration"] - 12
                s["duration"] = 12.0
        if overflow <= 0 or len(shots) == 1:
            break
        room = sum(max(0.0, 12 - s["duration"]) for s in shots)
        if room <= 0:
            break
        for s in shots:
            add = min(max(0.0, 12 - s["duration"]), overflow * max(0.0, 12 - s["duration"]) / room)
            s["duration"] = round(s["duration"] + add, 2)

    # 校准总时长到目标值
    diff = round(total - sum(s["duration"] for s in shots), 2)
    if shots and abs(diff) < 12:
        shots[-1]["duration"] = max(2.0, min(12.0, round(shots[-1]["duration"] + diff, 2)))
    return shots


def _visual_prompt(project: Any, scene_obj: dict, action: str, scene: dict, char_by_id: dict) -> str:
    names = [char_by_id[c]["name"] for c in scene.get("characters", []) if c in char_by_id]
    who = "、".join(names) if names else "空镜"
    return (
        f"{scene.get('location', '')}，{scene.get('time', '')}，{who}。{action}。"
        f"3D animation, {project.visual_style}, {scene_obj.get('lighting', '')}, "
        f"{scene.get('emotion', '')}情绪, cinematic composition, consistent character design"
    )


def _refs(scene_obj: dict, scene: dict, char_by_id: dict) -> list[str]:
    refs = []
    for cid in scene.get("characters", []):
        if cid in char_by_id:
            refs.append(f"{cid}_REF_01")
    if scene_obj.get("id"):
        refs.append(f"{scene_obj['id']}_REF_01")
    return refs


# --------------------------------------------------------------------------- 发布文案
def build_publish(project: Any, episode: dict, outline: dict) -> dict:
    title = outline.get("episode_title") or episode.get("title") or episode["id"]
    return {
        "title": f"{title}｜{project.name} 第{episode['index']}集",
        "description": (outline.get("main_plot") or episode.get("logline", ""))[:180],
        "hashtags": ["#AI漫剧", "#3D动画", f"#{project.genre}", "#连载更新"],
        "cover_text": f"第{episode['index']}集 · {outline.get('ending_hook', '')[:16]}",
        "schedule": {"platform": "待定", "release_at": None, "note": "需人工确认授权后发布"},
    }
