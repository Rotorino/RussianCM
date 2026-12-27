using Content.Client.Light;
using Content.Shared.CMU14.Round.GunGame;
using Robust.Client.Graphics;
using Robust.Client.Player;
using Robust.Shared.Enums;

namespace Content.Client.CMU14.Round.GunGame;

/// <summary>Replace the sky, roof and sun-shadow pass before local lights and field of view.</summary>
public sealed class CMUGunGameDaylight : Overlay
{
    private readonly IEntityManager _entities;
    private readonly IPlayerManager _players;
    private static readonly Color Noon = Color.FromHex("#F5F0DF");
    public override OverlaySpace Space => OverlaySpace.BeforeLighting;

    public CMUGunGameDaylight(IEntityManager entities, IPlayerManager players)
    {
        _entities = entities;
        _players = players;
        ZIndex = AfterLightTargetOverlay.ContentZIndex + 2;
    }

    protected override bool BeforeDraw(in OverlayDrawArgs args) =>
        args.Viewport.Eye != null && _players.LocalEntity is { } uid && _entities.HasComponent<CMUGunGameComponent>(uid);

    protected override void Draw(in OverlayDrawArgs args)
    {
        args.WorldHandle.RenderInRenderTarget(args.Viewport.LightRenderTarget, static () => { }, Noon);
    }
}
