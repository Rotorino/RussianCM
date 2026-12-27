using Content.Shared.CMU14.Ghost;
using Robust.Client.GameObjects;
using Robust.Shared.Prototypes;

namespace Content.Client.CMU14.Ghost;

public sealed partial class CMUAdminGhostSkinSystem : EntitySystem
{
    [Dependency] private IPrototypeManager _prototypes = default!;
    [Dependency] private SpriteSystem _sprites = default!;

    public override void Initialize()
    {
        SubscribeLocalEvent<CMUAdminGhostSkinComponent, AfterAutoHandleStateEvent>(OnSkin);
    }

    private void OnSkin(Entity<CMUAdminGhostSkinComponent> ent, ref AfterAutoHandleStateEvent args)
    {
        if (_prototypes.TryIndex(ent.Comp.Skin, out var skin) && TryComp(ent, out SpriteComponent? sprite))
            _sprites.LayerSetSprite((ent, sprite), "ghostVariant", skin.Icon);
    }
}
