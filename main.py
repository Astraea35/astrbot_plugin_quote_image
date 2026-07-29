{
  "default_style": {
    "description": "默认样式编号（1-5）。1.黑底白字 2.现代毛玻璃 3.落霞文楷 4.iPhone液态玻璃 5.QQ原生。",
    "type": "string",
    "options": ["1", "2", "3", "4", "5"],
    "default": "1"
  },
  "dark_mode": {
    "description": "全局默认深色模式（可在指令中加“白”或“黑”临时覆盖）。",
    "type": "bool",import os
import asyncio
import base64
import uuid
import re
from datetime import datetime
from astrbot.api.event import filter, AstrMessageEvent
from astrbot.api.star import Context, Star, register
from astrbot.api.message_components import Reply, Image
from astrbot.api import logger
from playwright.async_api import async_playwright

@register("quote_image", "Author", "名人名言生成器", "1.4.5", "支持样式2与样式4的背景模糊程度独立控制及终极液态玻璃光学调优")
class QuoteImagePlugin(Star):
    def __init__(self, context: Context, config: dict = None):
        super().__init__(context)
        self.config = config or {}
        self.plugin_dir = os.path.dirname(os.path.abspath(__file__))
        self.temp_dir = os.path.join(self.plugin_dir, "temp")
        os.makedirs(self.temp_dir, exist_ok=True)

    async def _get_target_info(self, event: AstrMessageEvent):
        target_text = ""
        target_name = ""
        target_uid = ""
        target_img = ""
        target_title = ""
        msg_time = ""
        
        reply_comp = next((c for c in event.message_obj.message if isinstance(c, Reply)), None)
        if reply_comp and event.get_platform_name() == "aiocqhttp":
            try:
                res = await event.bot.api.call_action('get_msg', message_id=reply_comp.id)
                sender = res.get('sender', {})
                target_name = sender.get('card') or sender.get('nickname') or "某群友"
                target_uid = str(sender.get('user_id'))
                target_title = sender.get('title', '')
                
                time_int = res.get('time', 0)
                if time_int:
                    msg_time = datetime.fromtimestamp(time_int).strftime("%m-%d %H:%M:%S")
                
                msg_data = res.get('message', [])
                if isinstance(msg_data, list):
                    for m in msg_data:
                        if m['type'] == 'text':
                            target_text += m['data']['text']
                        elif m['type'] == 'image' and not target_img:
                            target_img = m['data']['url']
                else:
                    target_text = str(msg_data)
            except Exception as e:
                logger.error(f"[AQT] 获取引用消息内容失败: {e}")
                
        if not msg_time:
            msg_time = datetime.now().strftime("%m-%d %H:%M:%S")
            
        return target_text.strip(), target_name, target_uid, target_img, target_title, msg_time

    def _get_font_size(self, sentence_length, base_size, decrease_rate, threshold):
        if sentence_length < threshold:
            return base_size - decrease_rate * sentence_length
        return base_size - decrease_rate * threshold

    def _get_timestamp(self):
        return datetime.now().strftime("%Y/%m/%d %H:%M:%S")

    def _generate_html(self, text, name, avatar_url, img_url, style_idx, is_dark, title, real_time):
        timestamp = self._get_timestamp()
        sentence_length = len(text)

        sentence_font_size = self._get_font_size(sentence_length, 64, 0.15, 150)
        username_font_size = self._get_font_size(sentence_length, 42, 0.1, 150)

        content_img_html = f'<img src="{img_url}" style="max-width: 100%; max-height: 400px; border-radius: 16px; margin-top: 20px; box-shadow: 0 4px 12px rgba(0,0,0,0.3); object-fit: contain;">' if img_url else ""

        html_head = """
        <head>
            <meta charset="UTF-8">
            <link rel="preconnect" href="https://fonts.googleapis.com">
            <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
            <link href="https://fonts.googleapis.com/css2?family=Noto+Serif+SC:wght@600&display=swap" rel="stylesheet">
            <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/lxgw-wenkai-screen-webfont@1.1.0/style.css" />
        </head>
        """

        base_css = """
        body { margin: 0; padding: 0; }
        #capture_zone {
            width: 1280px; min-height: 380px; box-sizing: border-box;
            display: flex; align-items: stretch; justify-content: center;
            position: relative; overflow: hidden;
        }
        #content-wrapper {
            width: 100%; position: relative; z-index: 2;
            display: flex; flex-direction: row; align-items: center; gap: 40px;
            box-sizing: border-box;
        }
        """

        style_css = ""
        bg_html = ""
        svg_engine_html = ""
        
        # 默认排版 DOM (1-4 共用)
        body_content = f"""
        <div id='content-wrapper'>
            <div class='avatar' style="background-image: url('{avatar_url}'); width: 180px; height: 180px; border-radius: 50%; background-size: cover; background-position: center; flex-shrink: 0;"></div>
            <div class='quote' style="flex: 1; display: flex; flex-direction: column; justify-content: center; min-width: 0; padding: 10px 0;">
                <div class='sentence' style="font-size: {sentence_font_size}px; word-break: break-word; line-height: 1.4; white-space: pre-wrap;">"{text}"</div>
                {content_img_html}
                <div class='info-group' style="display: flex; flex-direction: column; align-items: flex-end; margin-top: 24px;">
                    <div class='username' style="font-size: {username_font_size}px; font-weight: bold; opacity: 0.9;">—— {name}</div>
                    <div class='timestamp' style="font-size: 20px; margin-top: 6px; opacity: 0.7; font-family: sans-serif;">{timestamp}</div>
                </div>
            </div>
        </div>
        """

        if style_idx == "1":
            bg_color = "#111" if is_dark else "#fff"
            text_color = "#fff" if is_dark else "#111"
            style_css = f"""
            #capture_zone {{ background: {bg_color}; padding: 40px 60px; font-family: 'Noto Serif SC', sans-serif; color: {text_color}; }}
            .sentence {{ text-shadow: 1px 1px 3px rgba(128,128,128,0.3); }}
            """
        
        elif style_idx == "2":
            bg_color = "rgba(0,0,0,0.55)" if is_dark else "rgba(255,255,255,0.65)"
            text_color = "#fff" if is_dark else "#111"
            
            # 读取样式2独立的高斯模糊参数
            s2_bg_blur = self.config.get("s2_bg_blur", 40)
            
            bg_html = f"<div class='bg-image' style=\"position: absolute; top: -80px; left: -80px; right: -80px; bottom: -80px; background-image: url('{avatar_url}'); background-size: cover; background-position: center; filter: blur({s2_bg_blur}px) brightness(0.8); z-index: 1;\"></div>"
            style_css = f"""
            #capture_zone {{ padding: 50px; font-family: 'Noto Serif SC', sans-serif; color: {text_color}; }}
            #content-wrapper {{ background: {bg_color}; backdrop-filter: blur(24px) saturate(180%); border-radius: 24px; padding: 40px 50px; box-shadow: 0 8px 32px rgba(0,0,0,0.25); }}
            .avatar {{ box-shadow: 0 4px 20px rgba(0,0,0,0.3); }}
            .sentence {{ text-shadow: 0 2px 8px rgba(0,0,0,0.4); }}
            """
        
        elif style_idx == "3":
            body_bg = "#222" if is_dark else "#f0f2f5"
            card_bg = "rgba(0,0,0,0.75)" if is_dark else "#ffffff"
            text_color = "#eee" if is_dark else "#222"
            name_color = "#aaa" if is_dark else "#4A90E2"
            box_shadow = "0 4px 16px rgba(0,0,0,0.4)" if is_dark else "0 4px 16px rgba(0,0,0,0.06)"
            style_css = f"""
            #capture_zone {{ background: {body_bg}; padding: 50px; font-family: 'LXGW WenKai Screen', sans-serif; color: {text_color}; }}
            #content-wrapper {{ background: {card_bg}; border-radius: 24px; padding: 40px 50px; box-shadow: {box_shadow}; }}
            .avatar {{ border-radius: 24px !important; }}
            .username {{ color: {name_color}; }}
            """

        elif style_idx == "4":
            # 读取样式4独立的液态玻璃参数，调整了部分默认值让流动感更强
            s4_bg_blur = self.config.get("s4_bg_blur", 20)
            lg_inner_shadow_blur = self.config.get("lg_inner_shadow_blur", 25)
            lg_inner_shadow_spread = self.config.get("lg_inner_shadow_spread", -6)
            lg_tint_opacity = self.config.get("lg_tint_opacity", 10) / 100.0
            lg_frost_blur = self.config.get("lg_frost_blur", 0)
            lg_noise_freq = self.config.get("lg_noise_freq", 0.005)
            lg_noise_strength = self.config.get("lg_noise_strength", 90)

            if is_dark:
                text_color = "#fff"
                avatar_border = "rgba(255,255,255,0.15)"
                bg_tint = f"rgba(0, 0, 0, {lg_tint_opacity})"
                box_shadow_extra = "inset 0 1px 1px rgba(255,255,255,0.1), inset 0 -5px 15px rgba(255,255,255,0.02)"
            else:
                text_color = "#1d1d1f"
                avatar_border = "rgba(255,255,255,0.5)"
                bg_tint = f"rgba(255, 255, 255, {lg_tint_opacity})"
                box_shadow_extra = "inset 0 2px 4px rgba(255,255,255,0.8), inset 0 -5px 15px rgba(255,255,255,0.2)"

            svg_engine_html = f"""
            <svg xmlns="http://www.w3.org/2000/svg" style="position: absolute; width: 0; height: 0;">
                <defs>
                    <filter id="glass-distortion" x="-20%" y="-20%" width="140%" height="140%">
                        <feTurbulence type="fractalNoise" baseFrequency="{lg_noise_freq}" numOctaves="2" result="noise" />
                        <feColorMatrix type="matrix" values="1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 0.5 0" in="noise" result="coloredNoise" />
                        <feDisplacementMap in="SourceGraphic" in2="coloredNoise" scale="{lg_noise_strength}" xChannelSelector="R" yChannelSelector="G" />
                    </filter>
                </defs>
            </svg>
            """

            # 样式4专用模糊度 s4_bg_blur
            bg_html = f"<div class='bg-image' style=\"position: absolute; top: -80px; left: -80px; right: -80px; bottom: -80px; background-image: url('{avatar_url}'); background-size: cover; background-position: center; filter: blur({s4_bg_blur}px) saturate(220%) brightness(1.05); z-index: 1;\"></div>"
            
            style_css = f"""
            #capture_zone {{ padding: 60px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; color: {text_color}; }}
            #content-wrapper {{ 
                position: relative; isolation: isolate;
                border-radius: 40px; padding: 50px 60px; 
                box-shadow: 0 15px 35px rgba(0,0,0,0.2), {box_shadow_extra}; 
                background: {bg_tint};
            }}
            #content-wrapper::before {{
                content: ''; position: absolute; inset: 0; z-index: -1;
                border-radius: 40px;
                box-shadow: inset 0 0 {lg_inner_shadow_blur}px {lg_inner_shadow_spread}px rgba(255,255,255,0.8);
                pointer-events: none;
            }}
            #content-wrapper::after {{
                content: ''; position: absolute; inset: 0; z-index: -2;
                border-radius: 40px;
                backdrop-filter: blur({lg_frost_blur}px);
                -webkit-backdrop-filter: blur({lg_frost_blur}px);
                filter: url(#glass-distortion);
                -webkit-filter: url(#glass-distortion);
            }}
            .avatar {{ border-radius: 36px !important; box-shadow: 0 12px 24px rgba(0,0,0,0.15); border: 2px solid {avatar_border}; position: relative; z-index: 5; }}
            .sentence {{ font-weight: 500; letter-spacing: -0.5px; text-shadow: 0 2px 10px rgba(0,0,0,0.05); position: relative; z-index: 5; }}
            .username {{ font-weight: 600; opacity: 0.95; position: relative; z-index: 5; }}
            .timestamp {{ font-weight: 400; opacity: 0.6; position: relative; z-index: 5; }}
            """

        elif style_idx == "5":
            body_bg = "#1e1e1e" if is_dark else "#f3f4f6"
            bubble_bg = "#2c2c2e" if is_dark else "#ffffff"
            text_color = "#ffffff" if is_dark else "#000000"
            name_color = "#8a8a8a"
            time_color = "#8a8a8a"
            
            badge_bg = "#3a2554" if is_dark else "#ebdcf5"
            badge_text = "#c48df5" if is_dark else "#8a48d5"
            
            badge_html = f"<span style='background: {badge_bg}; color: {badge_text}; font-size: 24px; padding: 4px 10px; border-radius: 6px; margin-left: 12px; font-weight: 500;'>{title}</span>" if title else ""

            style_css = f"""
            #capture_zone {{ background: {body_bg}; padding: 60px; font-family: 'PingFang SC', 'Microsoft YaHei', sans-serif; align-items: flex-start !important; justify-content: flex-start !important; }}
            .qq-wrapper {{ display: flex; flex-direction: row; width: 100%; z-index: 2; position: relative; gap: 24px; }}
            .qq-avatar {{ width: 100px; height: 100px; border-radius: 50%; background-image: url('{avatar_url}'); background-size: cover; background-position: center; flex-shrink: 0; }}
            .qq-right {{ display: flex; flex-direction: column; flex: 1; max-width: 85%; }}
            .qq-header {{ display: flex; align-items: center; margin-bottom: 12px; }}
            .qq-name {{ font-size: 32px; color: {name_color}; font-weight: 500; }}
            .qq-time {{ font-size: 26px; color: {time_color}; margin-left: 16px; }}
            .qq-bubble {{ background: {bubble_bg}; color: {text_color}; border-radius: 8px 24px 24px 24px; padding: 28px 36px; display: inline-block; box-shadow: 0 2px 8px rgba(0,0,0,0.05); }}
            .qq-text {{ font-size: 46px; line-height: 1.5; white-space: pre-wrap; word-break: break-word; }}
            """
            
            body_content = f"""
            <div class='qq-wrapper'>
                <div class='qq-avatar'></div>
                <div class='qq-right'>
                    <div class='qq-header'>
                        <span class='qq-name'>{name}</span>
                        {badge_html}
                        <span class='qq-time'>{real_time}</span>
                    </div>
                    <div class='qq-bubble'>
                        <div class='qq-text'>{text}</div>
                        {content_img_html}
                    </div>
                </div>
            </div>
            """

        full_html = f"""
        <html>
        {html_head}
        <style>{base_css}{style_css}</style>
        <body>
            {svg_engine_html}
            <div id='capture_zone'>
                {bg_html}
                {body_content}
            </div>
        </body>
        </html>
        """
        return full_html

    @filter.event_message_type(filter.EventMessageType.ALL)
    async def make_quote(self, event: AstrMessageEvent):
        match = re.search(r'(?i)aqt(.*)', event.message_str)
        if not match:
            return
            
        event.stop_event()
        args_str = match.group(1).strip()

        style_idx = None
        for s in ["1", "2", "3", "4", "5"]:
            if s in args_str:
                style_idx = s
                break
        if not style_idx:
            style_idx = str(self.config.get("default_style", "1"))

        is_dark = self.config.get("dark_mode", True)
        if "黑" in args_str:
            is_dark = True
        elif "白" in args_str:
            is_dark = False

        text, name, uid, img_url, target_title, msg_time = await self._get_target_info(event)
        
        if not text and not img_url:
            yield event.plain_result("⚠️ 请先回复一条包含文字或图片的消息。")
            return

        avatar_url = f"http://q1.qlogo.cn/g?b=qq&nk={uid}&s=640"
        
        html_content = self._generate_html(text, name, avatar_url, img_url, style_idx, is_dark, target_title, msg_time)
        file_path = os.path.join(self.temp_dir, f"aqt_{uuid.uuid4().hex[:8]}.png")

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(args=["--no-sandbox", "--disable-setuid-sandbox"])
                context = await browser.new_context(device_scale_factor=1)
                page = await context.new_page()
                
                await page.set_viewport_size({"width": 1280, "height": 800})
                await page.set_content(html_content)
                await page.wait_for_load_state("networkidle")
                
                element = await page.query_selector("#capture_zone")
                await element.screenshot(path=file_path, omit_background=True)
                await browser.close()

            send_mode = self.config.get("send_mode", "作为图片发送")
            if send_mode == "作为文件发送":
                with open(file_path, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode()
                msg = [{"type": "file", "data": {"file": f"base64://{b64}", "name": "名言梗图.png"}}]
                target = event.message_obj.group_id or event.message_obj.sender.user_id
                action = 'send_group_msg' if event.message_obj.group_id else 'send_private_msg'
                await event.bot.api.call_action(action, group_id=int(target) if event.message_obj.group_id else None, user_id=int(target) if not event.message_obj.group_id else None, message=msg)
            else:
                yield event.chain_result([Image.fromFileSystem(file_path)])

            async def delayed_remove(p):
                await asyncio.sleep(20); os.remove(p) if os.path.exists(p) else None
            asyncio.create_task(delayed_remove(file_path))

        except Exception as e:
            logger.error(f"[AQT] 渲染报错: {e}")
            yield event.plain_result(f"❌ 渲染失败: {str(e)}")
    "default": true
  },
  "send_mode": {
    "description": "输出方式：‘作为图片发送’直接显示；‘作为文件发送’支持原图保存。",
    "type": "string",
    "options": ["作为图片发送", "作为文件发送"],
    "default": "作为图片发送"
  },
  "s2_bg_blur": {
    "description": "[样式2专属] 现代毛玻璃背景模糊半径 (px) - 建议较大数值(如40)",
    "type": "int",
    "default": 40
  },
  "s4_bg_blur": {
    "description": "[样式4专属] 液态玻璃背景模糊半径 (px) - 建议适中数值(如35)，保留折射细节",
    "type": "int",
    "default": 35
  },
  "lg_inner_shadow_blur": {
    "description": "[样式4专属] 内阴影模糊半径 (px) - 控制玻璃边缘高光的柔和度",
    "type": "int",
    "default": 15
  },
  "lg_inner_shadow_spread": {
    "description": "[样式4专属] 内阴影扩散半径 (px) - 控制玻璃边缘高光的范围",
    "type": "int",
    "default": -5
  },
  "lg_tint_opacity": {
    "description": "[样式4专属] 玻璃染色透明度 (%) - 控制水滴的浑浊度(0为纯净)",
    "type": "int",
    "default": 0
  },
  "lg_frost_blur": {
    "description": "[样式4专属] 霜冻模糊半径 (px) - 给玻璃增加一层磨砂感",
    "type": "int",
    "default": 0
  },
  "lg_noise_freq": {
    "description": "[样式4专属] 水波细密度 (0.001 - 0.1) - 数值越大水波纹越密",
    "type": "float",
    "default": 0.008
  },
  "lg_noise_strength": {
    "description": "[样式4专属] 水波扭曲度 - 控制底层背景被水波折射的力度",
    "type": "int",
    "default": 77
  }
}