using System.Numerics;
using Robust.Client.Graphics;
using Robust.Client.UserInterface;
using Robust.Client.UserInterface.Controls;

namespace Content.Client.CMU14.Lobby;

/// <summary>One item, empty slot or tint. The selection mark stays visible on every color.</summary>
internal sealed class CMUGunGameArmoryTile : BaseButton
{
    public Texture? Icon;
    public Color IconColor = Color.White;
    public Color? Tint;
    public bool Selected;

    protected override void Draw(DrawingHandleScreen handle)
    {
        var hover = DrawMode is DrawModeEnum.Hover or DrawModeEnum.Pressed;
        var edge = Color.FromHex(Selected ? "#7BE5D4" : hover ? "#ABBDD8" : "#344358");
        var size = (Vector2) PixelSize;
        if (size.X < 12 || size.Y < 12)
            return;

        handle.DrawRect(PixelSizeBox, Color.FromHex(Selected ? "#183E40" : hover ? "#293B50" : "#182131"));
        handle.DrawRect(new UIBox2(Vector2.Zero, size - Vector2.One), edge, false);
        var inset = new Vector2(5 * UIScale);
        if (Tint is { } tint)
            handle.DrawRect(new UIBox2(inset, size - inset), Disabled ? tint.WithAlpha(0.28f) : tint);
        else if (Icon is { } icon)
            handle.DrawTextureRect(icon, new UIBox2(inset, size - inset), IconColor);
        else
        {
            var center = size / 2;
            var radius = size.X * 0.2f;
            handle.DrawCircle(center, radius, Color.FromHex("#A3B6C7"), false);
            var diagonal = new Vector2(0.71f, -0.71f) * radius;
            handle.DrawLine(center - diagonal, center + diagonal, Color.FromHex("#A3B6C7"));
        }

        if (!Selected)
            return;

        handle.DrawRect(new UIBox2(0, size.Y - 3 * UIScale, size.X, size.Y), edge);
        var corner = size - new Vector2(13 * UIScale);
        handle.DrawRect(new UIBox2(corner, size), edge);
        var ink = Color.FromHex("#092329");
        var mid = corner + new Vector2(5, 9) * UIScale;
        handle.DrawLine(corner + new Vector2(2, 6) * UIScale, mid, ink);
        handle.DrawLine(mid, corner + new Vector2(11, 3) * UIScale, ink);
    }
}

public sealed class CMUGunGamePreviewGrid : Control
{
    protected override void Draw(DrawingHandleScreen handle)
    {
        var size = (Vector2) PixelSize;
        var center = size / 2;
        var grid = Color.FromHex("#203343");
        var step = 24 * UIScale;
        for (var x = center.X % step; x < size.X; x += step)
            handle.DrawLine(new Vector2(x, 0), new Vector2(x, size.Y), grid);
        for (var y = center.Y % step; y < size.Y; y += step)
            handle.DrawLine(new Vector2(0, y), new Vector2(size.X, y), grid);

        var accent = Color.FromHex("#578D98");
        for (var i = 0; i < 4; i++)
        {
            var dir = new Vector2(i % 2 == 0 ? 1 : -1, i < 2 ? 1 : -1);
            var corner = center - (center - new Vector2(2)) * dir;
            handle.DrawLine(corner, corner + Vector2.UnitX * dir * step * 0.6f, accent);
            handle.DrawLine(corner, corner + Vector2.UnitY * dir * step * 0.6f, accent);
        }
    }
}
