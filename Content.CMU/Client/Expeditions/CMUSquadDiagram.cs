using System.Numerics;
using Content.Shared.CMU14.Expeditions;
using Robust.Client.Graphics;
using Robust.Client.UserInterface;
using Robust.Shared.Input;

namespace Content.Client.CMU14.Expeditions;

public sealed class CMUSquadDiagram : Control
{
    public CMUSquadDiagram() => RectClipContent = true;

    private List<CMUSquadMemberView> _members = new();
    private CMUSquadMemberView? _selected;
    public CMUXenoZoneView? Zone { get; set; }
    public (int Map, Vector2 Center, int Radius)? Preview { get; set; }
    public event Action<int, Vector2>? PickDestination;
    private (int Map, Vector2 Origin, float Scale)? _projection;

    protected override void KeyBindDown(GUIBoundKeyEventArgs args)
    {
        base.KeyBindDown(args);
        if (args.Function != EngineKeyFunctions.UIClick || PickDestination == null ||
            _projection is not { Scale: > 0 } view) return;
        var delta = ((Vector2) args.RelativePixelPosition - PixelSize / 2) / view.Scale;
        var point = view.Origin + new Vector2(delta.X, -delta.Y);
        PickDestination(view.Map, point.Floored() + new Vector2(.5f));
        args.Handle();
    }

    public void SetMembers(List<CMUSquadMemberView> members, CMUSquadMemberView? selected)
    {
        if (selected == null) _projection = null;
        _members = members;
        _selected = selected;
    }

    protected override void Draw(DrawingHandleScreen handle)
    {
        handle.DrawRect(new UIBox2(Vector2.Zero, PixelSize), Color.FromHex("#111A22"));
        if (_selected is not { } selected)
            return;
        var center = PixelSize / 2;
        var zone = Zone?.Map == selected.Map ? Zone : null;
        var extent = 24f;
        if (zone != null)
        {
            var distance = Vector2.Abs(zone.Center - selected.Position);
            extent = MathF.Max(extent, MathF.Max(distance.X, distance.Y) + zone.Radius + 2);
        }
        if (Preview is {} area && area.Map == selected.Map)
        {
            var distance = Vector2.Abs(area.Center - selected.Position);
            extent = MathF.Max(extent, MathF.Max(distance.X, distance.Y) + area.Radius + 2);
        }
        var scale = MathF.Min(PixelSize.X, PixelSize.Y) / (2 * extent);
        _projection = (selected.Map, selected.Position, scale);
        Vector2 Project(Vector2 point) => center + new Vector2(point.X - selected.Position.X, selected.Position.Y - point.Y) * scale;
        var spacing = 4;
        while (extent > spacing * 10) spacing *= 2;
        for (var offset = -10 * spacing; offset <= 10 * spacing; offset += spacing)
        {
            handle.DrawLine(center + new Vector2(offset, -extent) * scale, center + new Vector2(offset, extent) * scale, Color.FromHex("#243441"));
            handle.DrawLine(center + new Vector2(-extent, offset) * scale, center + new Vector2(extent, offset) * scale, Color.FromHex("#243441"));
        }
        if (zone != null)
        {
            handle.DrawCircle(Project(zone.Center), zone.Radius * scale, Color.FromHex("#52D3A4"), false);
            var size = new Vector2(MathF.Max(.65f, .42f * scale));
            var planned = Color.FromHex("#51697D");
            var built = Color.FromHex("#B08BFF");
            foreach (var tile in zone.Planned)
                handle.DrawRect(new UIBox2(Project(tile) - size, Project(tile) + size), planned);
            foreach (var tile in zone.Built)
                handle.DrawRect(new UIBox2(Project(tile) - size, Project(tile) + size), built);
            foreach (var node in zone.Sources)
                handle.DrawCircle(Project(node), 3, Color.FromHex("#52D3A4"));
        }
        if (Preview is {} pending && pending.Map == selected.Map && (pending.Center != zone?.Center || pending.Radius != zone?.Radius))
        {
            var point = Project(pending.Center);
            var tint = Color.FromHex("#FFBA64");
            handle.DrawCircle(point, scale * pending.Radius, tint, false);
            handle.DrawLine(point - Vector2.UnitX * 5, point + Vector2.UnitX * 5, tint);
            handle.DrawLine(point - Vector2.UnitY * 5, point + Vector2.UnitY * 5, tint);
        }
        var previous = selected.Position;
        foreach (var point in selected.Route)
        {
            handle.DrawLine(Project(previous), Project(point), Color.Cyan);
            previous = point;
        }
        if (selected.Target is { } target)
        {
            handle.DrawLine(center, Project(target), Color.Red);
            handle.DrawCircle(Project(target), 5, Color.Red);
        }
        if (selected.Destination is { } destination)
            handle.DrawCircle(Project(destination), 6, Color.Yellow, false);
        if (selected.Cover is { } cover)
            handle.DrawCircle(Project(cover), 7, Color.Green, false);
        foreach (var rejected in selected.RejectedCover)
            handle.DrawCircle(Project(rejected), 7, Color.Orange, false);
        foreach (var member in _members)
            if (member.Map == selected.Map)
            {
                var point = Project(member.Position);
                var color = !member.Active ? Color.Gray : member.Injured ? Color.Orange : Color.White;
                handle.DrawCircle(point, 4, color);
                if (member.Entity == selected.Entity)
                    handle.DrawCircle(point, 8, Color.Cyan, false);
                if (!member.Active)
                {
                    handle.DrawLine(point - new Vector2(5), point + new Vector2(5), color);
                    handle.DrawLine(point + new Vector2(-5, 5), point + new Vector2(5, -5), color);
                }
            }
    }
}
