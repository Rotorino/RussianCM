using Content.Shared._RMC14.Cassette;
using Content.Shared._RuMC14.Cassette;
using Robust.Client.GameObjects;
using Robust.Shared.Audio.Components;

namespace Content.Client._RuMC14.Cassette;

public sealed class RuMCPublicCassetteVisualsSystem : EntitySystem
{
    [Dependency] private SpriteSystem _sprite = default!;

    public override void Initialize()
    {
        SubscribeLocalEvent<CassettePlayerComponent, CassettePlayerStateChangedEvent>(OnPlayerState);
    }

    private void OnPlayerState(Entity<CassettePlayerComponent> ent, ref CassettePlayerStateChangedEvent args)
    {
        if (!HasComp<RuMCPublicCassettePlayerComponent>(ent) ||
            !TryComp(ent, out SpriteComponent? sprite) ||
            !sprite.LayerMapTryGet("cassette_music", out var layer))
        {
            return;
        }

        _sprite.LayerSetVisible((ent.Owner, sprite), layer, args.State == AudioState.Playing);
    }
}
