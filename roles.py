import discord
from discord import app_commands
import dashboard
from dashboard import FIELDS, cfg

CATEGORIES = {
 "species": ("🤖 Choose your species", "🤖|Protogen|18FFFF\n⚙️|Synth|EA80FC\n🌿|Organic|A1887F"),
 "interests": ("🎨 What are you into?", "🖌️|Pixel Artist|FF80AB\n🎮|Gamer Module|76FF03\n🎵|Audio Driver|448AFF\n🔧|Tinkerer|FF6E40"),
 "pings": ("🔔 Which pings do you want?", "📢|Ping Receiver|90A4AE\n🎉|Event Signal|FFFF00"),
}
new = {"roles_ch": ("Role picker", "Role picker channel", "pick-your-roles")}
for key, (title, lines) in CATEGORIES.items():
    new[f"{key}_title"] = ("Role picker", f"{key.title()}: embed title", title)
    new[f"{key}_roles"] = ("Role picker", f"{key.title()}: emoji|role|hex colour, one per line", lines)
FIELDS.update(new)
for k, v in new.items():
    cfg.setdefault(k, v[2])

def options(key):
    for line in cfg[f"{key}_roles"].splitlines():
        parts = [p.strip() for p in line.split("|")]
        if len(parts) == 3 and all(parts):
            yield parts

def listed(name):
    return any(n == name for k in CATEGORIES for _, n, _ in options(k))

class RoleButton(discord.ui.DynamicItem[discord.ui.Button], template=r"pick:(?P<name>.+)"):
    def __init__(self, name, emoji=None):
        super().__init__(discord.ui.Button(label=name, emoji=emoji, custom_id=f"pick:{name}"[:100]))
        self.name = name

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["name"], item.emoji)

    async def callback(self, i):
        role = discord.utils.get(i.guild.roles, name=self.name)
        # only listed roles without any permissions can be self-assigned
        if not role or not listed(self.name) or role.permissions.value:
            return await i.response.send_message("That role isn't available. Ask staff.", ephemeral=True)
        await i.response.defer(ephemeral=True)
        try:
            if role in i.user.roles:
                await i.user.remove_roles(role)
                text = f"Removed **{role.name}**."
            else:
                await i.user.add_roles(role)
                text = f"You now have **{role.name}**."
        except discord.Forbidden:
            text = "I can't manage that role. Staff need to move my role above it."
        await i.followup.send(text, ephemeral=True)

@app_commands.command(description="Post the role picker")
@app_commands.default_permissions(administrator=True)
@app_commands.checks.has_permissions(administrator=True)
@app_commands.guild_only()
async def post_roles(i: discord.Interaction):
    await i.response.defer(ephemeral=True)
    g = i.guild
    ch = discord.utils.find(lambda c: c.name.split("┃")[-1] == cfg["roles_ch"], g.text_channels)
    if not ch:
        return await i.followup.send("Role picker channel not found.", ephemeral=True)
    for key in CATEGORIES:
        view, lines, colour = discord.ui.View(timeout=None), [], None
        for emoji, name, hexcode in list(options(key))[:25]:
            try: c = discord.Colour(int(hexcode.lstrip("#"), 16))
            except ValueError: c = discord.Colour.default()
            role = discord.utils.get(g.roles, name=name) or await g.create_role(
                name=name, colour=c, permissions=discord.Permissions.none())
            colour = colour or c
            lines.append(f"{emoji}  {role.mention}")
            view.add_item(RoleButton(name, emoji))
        if lines:
            embed = discord.Embed(title=cfg[f"{key}_title"][:256], colour=colour,
                                  description="\n".join(lines) + "\n\nPress a button to add or remove a role.")
            await ch.send(embed=embed, view=view)
    await i.followup.send(f"Posted in {ch.mention}.", ephemeral=True)

def register(bot):
    bot.add_dynamic_items(RoleButton)
    bot.tree.add_command(post_roles)
