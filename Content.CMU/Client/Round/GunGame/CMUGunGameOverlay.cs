using System.Numerics;
using Content.Client.Resources;
using Content.Shared.CMU14.Round.GunGame;
using Content.Shared.GameTicking;
using Robust.Client.Graphics;
using Robust.Client.Player;
using Robust.Client.ResourceManagement;
using Robust.Client.UserInterface;
using Robust.Shared.Enums;
using Robust.Shared.Timing;

namespace Content.Client.CMU14.Round.GunGame;

public sealed partial class CMUGunGameHudSystem : EntitySystem
{
    [Dependency] private IOverlayManager _overlays = default!;
    [Dependency] private IPlayerManager _players = default!;
    [Dependency] private IGameTiming _timing = default!;
    [Dependency] private IEyeManager _eye = default!;
    [Dependency] private IResourceCache _cache = default!;

    private readonly List<(TimeSpan Until, string Text)> _recent = new();
    private readonly CMUGunGameRings _mapRings = new();
    internal IReadOnlyList<(TimeSpan Until, string Text)> Recent => _recent;

    public override void Initialize()
    {
        base.Initialize();
        _overlays.AddOverlay(new CMUGunGameOverlay(EntityManager, _players, _timing, _eye,
            _cache.GetFont("/Fonts/NotoSans/NotoSans-Bold.ttf", 14),
            _cache.GetFont("/Fonts/NotoSans/NotoSans-Regular.ttf", 12), Recent));
        _overlays.AddOverlay(new CMUGunGameDaylight(EntityManager, _players));
        SubscribeNetworkEvent<CMUGunGameAdvanceEvent>(OnAdvance);
        SubscribeLocalEvent<RoundRestartCleanupEvent>(_ => _recent.Clear());
    }

    private void OnAdvance(CMUGunGameAdvanceEvent ev)
    {
        var line = Loc.GetString("cmu-gun-game-advance", ("name", ev.Player), ("level", ev.Level), ("stage", ev.Stage));
        _recent.Insert(0, (_timing.CurTime + TimeSpan.FromSeconds(6), line));
        if (_recent.Count > 3)
            _recent.RemoveAt(3);
    }

    public void DrawMap(DrawingHandleScreen handle, Func<Vector2, Vector2> project)
    {
        if (_players.LocalEntity is not { } uid || !TryComp(uid, out CMUGunGameComponent? game))
            return;

        _mapRings.Draw(handle, game, _timing.CurTime, project, true);
        var xform = Transform(uid);
        if (xform.MapID != game.Center.MapId || xform.GridUid is not { } grid)
            return;
        var at = EntityManager.System<SharedTransformSystem>().WithEntityId(xform.Coordinates, grid);
        var point = project(at.Position);
        handle.DrawCircle(point, 5, Color.Black);
        handle.DrawCircle(point, 3, Color.White);
    }

    public override void Shutdown()
    {
        _overlays.RemoveOverlay<CMUGunGameOverlay>();
        _overlays.RemoveOverlay<CMUGunGameDaylight>();
        base.Shutdown();
    }
}

public sealed class CMUGunGameOverlay(IEntityManager entities, IPlayerManager players, IGameTiming timing,
    IEyeManager eye, Font font, Font small, IReadOnlyList<(TimeSpan Until, string Text)> recent) : Overlay
{
    private static readonly Color Safe = Color.FromHex("#72EDC4");
    private static readonly Color Warning = Color.FromHex("#FFBE58");
    internal UIBox2? RadarBounds { get; private set; }

    internal static UIBox2 GetRadarBounds(UIBox2i view)
    {
        const float inset = 16;
        var diameter = 2 * Math.Clamp(view.Width * 0.058f, 46f, 76f);
        return UIBox2.FromDimensions(view.Right - inset - diameter, view.Top + inset, diameter, diameter);
    }

    private readonly CMUGunGameRings _worldRings = new();
    public override OverlaySpace Space => OverlaySpace.ScreenSpace;

    protected override bool BeforeDraw(in OverlayDrawArgs args) =>
        args.ViewportControl == eye.MainViewport && players.LocalEntity is { } uid &&
        entities.HasComponent<CMUGunGameComponent>(uid);

    protected override void Draw(in OverlayDrawArgs args)
    {
        if (args.ViewportControl is not { } view || players.LocalEntity is not { } uid ||
            !entities.TryGetComponent(uid, out CMUGunGameComponent? game))
            return;

        var handle = args.ScreenHandle;
        var bounds = args.ViewportBounds;
        var top = new Vector2(bounds.Left + bounds.Width / 2f, bounds.Top + 28);
        var position = entities.System<SharedTransformSystem>().GetMapCoordinates(uid);
        if (entities.TryGetComponent(uid, out CMUGunGameRadarComponent? radar))
        {
            // The rendered world can be letterboxed or clipped within the HUD panel.
            var visible = view is Control control ? bounds.Intersection(control.GlobalPixelRect) ?? bounds : bounds;
            var box = GetRadarBounds(visible);
            RadarBounds = box;
            var radius = box.Width / 2;
            var origin = box.Center;
            var grid = Safe.WithAlpha(0.35f);
            handle.DrawCircle(origin, radius, Color.FromHex("#04191ED4"));
            handle.DrawCircle(origin, radius, Safe.WithAlpha(0.8f), false);
            handle.DrawCircle(origin, radius / 2, grid, false);
            handle.DrawLine(origin - Vector2.UnitX * radius, origin + Vector2.UnitX * radius, grid);
            handle.DrawLine(origin - Vector2.UnitY * radius, origin + Vector2.UnitY * radius, grid);
            var player = view.WorldToScreen(position.Position);
            var scale = (radius - 5) / CMUGunGameRadarComponent.Range;
            foreach (var contact in radar.Contacts)
            {
                var distance = Vector2.Distance(position.Position, contact);
                var offset = view.WorldToScreen(contact) - player;
                if (distance > CMUGunGameRadarComponent.Range + 0.75f || offset.LengthSquared() < 0.01f)
                    continue;
                var dot = origin + Vector2.Normalize(offset) * distance * scale;
                handle.DrawCircle(dot, 5, Color.Black);
                handle.DrawCircle(dot, 3.5f, Warning);
            }
            handle.DrawCircle(origin, 4, Safe);
        }
        var sameMap = position.MapId == game.Center.MapId;
        var delta = game.Center.Position - position.Position;
        var outside = !sameMap || delta.LengthSquared() > game.Radius * game.Radius;
        var color = outside ? Warning : Safe;
        if (sameMap)
        {
            var center = view.WorldToScreen(game.Center.Position);
            _worldRings.Draw(handle, game, timing.CurTime, p => view.WorldToScreen(p), false);
            if (outside)
            {
                var player = view.WorldToScreen(position.Position);
                var direction = Vector2.Normalize(center - player);
                var side = new Vector2(-direction.Y, direction.X);
                var tip = player + direction * 90;
                handle.DrawLine(tip, tip - direction * 18, color);
                handle.DrawLine(tip, tip - direction * 9 + side * 7, color);
                handle.DrawLine(tip, tip - direction * 9 - side * 7, color);
            }
        }

        Label(top, Loc.GetString("cmu-gun-game-stage", ("level", game.Level), ("total", game.Total),
            ("stage", game.Stage)), Color.White);
        var feed = new Vector2(bounds.Left + 14, bounds.Top + bounds.Height * 0.32f);
        if (game.LeaderLevel > 1)
            FeedLine(Loc.GetString("cmu-gun-game-leader", ("name", game.Leader), ("level", game.LeaderLevel),
                ("total", game.Total)), Warning, 1);
        foreach (var (until, line) in recent)
        {
            var remaining = (float) (until - timing.CurTime).TotalSeconds;
            if (remaining > 0)
                FeedLine(line, Color.White, Math.Min(1, remaining));
        }
        if (game.RelocateAt is not { } deadline)
            return;

        var seconds = Math.Max(0, (int) Math.Ceiling((deadline - timing.CurTime).TotalSeconds));
        var message = !sameMap ? Loc.GetString("cmu-gun-game-other-map", ("seconds", seconds))
            : outside ? Loc.GetString("cmu-gun-game-outside", ("seconds", seconds),
                ("distance", (int) MathF.Ceiling(delta.Length() - game.Radius)))
            : Loc.GetString("cmu-gun-game-inside", ("seconds", seconds));
        Label(top + new Vector2(0, 26), message, color);

        void FeedLine(string line, Color ink, float fade)
        {
            var limit = Math.Min(310, bounds.Width * 0.32f);
            var size = handle.GetDimensions(small, line, 1);
            if (size.X > limit)
            {
                var width = handle.GetDimensions(small, "…", 1).X;
                var length = 0;
                foreach (var rune in line.EnumerateRunes())
                {
                    width += small.GetCharMetrics(rune, 1)?.Advance ?? 0;
                    if (width > limit)
                        break;
                    length += rune.Utf16SequenceLength;
                }
                line = line[..length] + "…";
                size = handle.GetDimensions(small, line, 1);
            }
            var height = size.Y + 8;
            handle.DrawRect(UIBox2.FromDimensions(feed, new Vector2(size.X + 20, height)),
                Color.FromHex("#08121C").WithAlpha(0.58f * fade));
            handle.DrawRect(UIBox2.FromDimensions(feed, new Vector2(3, height)), ink.WithAlpha(fade));
            handle.DrawString(small, feed + new Vector2(10, 4), line, 1, ink.WithAlpha(fade));
            feed.Y += height + 3;
        }

        void Label(Vector2 at, string text, Color ink)
        {
            var size = handle.GetDimensions(font, text, 1);
            handle.DrawRect(UIBox2.FromDimensions(at - size / 2 - new Vector2(8, 3), size + new Vector2(16, 6)),
                Color.Black.WithAlpha(0.76f));
            handle.DrawString(font, at - size / 2, text, ink);
        }
    }
}
