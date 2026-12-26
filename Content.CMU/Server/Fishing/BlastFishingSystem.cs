using System.Numerics;
using Content.Server.CMU14.Particles;
using Content.Shared.CMU14.Fishing.Components;
using Content.Shared.CMU14.Particles;
using Content.Shared.CMU14.ZLevels.Core.Components;
using Content.Shared.CMU14.ZLevels.Core.EntitySystems;
using Content.Shared.EntityTable;
using Content.Shared.Trigger;
using Content.Shared.Trigger.Components.Effects;
using Content.Shared.Trigger.Systems;
using Robust.Shared.Audio;
using Robust.Shared.Audio.Systems;
using Robust.Shared.Containers;
using Robust.Shared.Map;
using Robust.Shared.Prototypes;
using Robust.Shared.Random;
using Timer = Robust.Shared.Timing.Timer;

namespace Content.Server.CMU14.Fishing;

public sealed partial class BlastFishingSystem : EntitySystem
{
    [Dependency] private SharedAudioSystem _audio = default!;
    [Dependency] private SharedContainerSystem _container = default!;
    [Dependency] private EntityTableSystem _entityTable = default!;
    [Dependency] private EntityLookupSystem _lookup = default!;
    [Dependency] private CMUParticleEffectSystem _particles = default!;
    [Dependency] private IPrototypeManager _proto = default!;
    [Dependency] private IRobustRandom _random = default!;
    [Dependency] private SharedTransformSystem _transform = default!;
    [Dependency] private CMUSharedZLevelsSystem _zLevels = default!;

    private static readonly ProtoId<ParticleEffectPrototype> Splash = "CMUExplosionWaterSplashTiny";
    private static readonly SoundSpecifier SplashSound = new SoundPathSpecifier("/Audio/Effects/Fluids/watersplash.ogg");

    public override void Initialize()
    {
        base.Initialize();
        SubscribeLocalEvent<BlastFishingComponent, TriggerEvent>(OnTrigger);
        SubscribeLocalEvent<FloatingFishComponent, EntGotInsertedIntoContainerMessage>(OnPickedUp);
    }

    private void OnTrigger(Entity<BlastFishingComponent> ent, ref TriggerEvent args)
    {
        if (args.Key != null && args.Key != TriggerSystem.DefaultTriggerKey)
            return;

        // Smoke, flashbangs etc. don't kill fish.
        if (!HasComp<ExplodeOnTriggerComponent>(ent) || _container.IsEntityInContainer(ent))
            return;

        var coords = Transform(ent).Coordinates;
        if (!IsInWater(coords))
            return;

        var table = ent.Comp.FishTable;
        var count = _random.Next(ent.Comp.MinFish, ent.Comp.MaxFish + 1);
        var spread = ent.Comp.Spread;

        // Spawn after the blast so the fish aren't destroyed by it.
        Timer.Spawn(ent.Comp.Delay, () => SpawnFish(coords, table, count, spread));
    }

    private bool IsInWater(EntityCoordinates coords)
        => _lookup.GetEntitiesInRange<BlastFishableComponent>(coords, 0.1f).Count > 0;

    private void SpawnFish(EntityCoordinates coords, ProtoId<EntityTablePrototype> table, int count, float spread)
    {
        if (!Exists(coords.EntityId))
            return;

        // Dead fish float: surface them on the level above the blast.
        var position = _transform.ToMapCoordinates(coords);
        if (Transform(coords.EntityId).MapUid is { } map &&
            _zLevels.TryMapOffset((map, null), 1, out _, out var above))
        {
            position = new MapCoordinates(position.Position, above.MapId);
        }

        _audio.PlayPvs(SplashSound, _transform.ToCoordinates(position));

        for (var i = 0; i < count; i++)
        {
            foreach (var id in _entityTable.GetSpawns(_proto.Index(table).Table))
            {
                var target = position.Offset(_random.NextVector2(spread));
                var fish = Spawn(id, target);
                _particles.PlayPvs(new CMUParticleEffectEvent(new List<ProtoId<ParticleEffectPrototype>> { Splash }, target));

                // Without z-physics the fish can't sink through the open water.
                RemComp<CMUZFallingComponent>(fish);
                RemComp<CMUZPhysicsComponent>(fish);
                EnsureComp<FloatingFishComponent>(fish);
            }
        }
    }

    private void OnPickedUp(Entity<FloatingFishComponent> ent, ref EntGotInsertedIntoContainerMessage args)
    {
        // Once collected it falls like any other item again.
        EnsureComp<CMUZPhysicsComponent>(ent);
        RemCompDeferred<FloatingFishComponent>(ent);
    }
}
