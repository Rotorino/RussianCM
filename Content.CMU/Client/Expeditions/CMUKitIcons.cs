using System.Linq;
using Robust.Client.GameObjects;
using Robust.Client.UserInterface;
using Robust.Client.UserInterface.Controls;
using Robust.Shared.Prototypes;

namespace Content.Client.CMU14.Expeditions;

internal static class CMUKitIcons
{
    public static void Fill(BoxContainer row, IEnumerable<string> items, SpriteSystem sprites, IPrototypeManager prototypes)
    {
        row.RemoveAllChildren();
        foreach (var id in items.Distinct().Take(9))
        {
            if (!prototypes.TryIndex<EntityPrototype>(id, out var item))
                continue;
            row.AddChild(new TextureRect
            {
                Texture = sprites.GetPrototypeIcon(item).Default,
                CanShrink = true,
                Stretch = TextureRect.StretchMode.KeepAspectCentered,
                SetSize = new(32, 32),
                ToolTip = $"{item.Name} · {item.ID}",
                MouseFilter = Control.MouseFilterMode.Stop,
            });
        }
        row.Visible = row.ChildCount > 0;
    }
}
