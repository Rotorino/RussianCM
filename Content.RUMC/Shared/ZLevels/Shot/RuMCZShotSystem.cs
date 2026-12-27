using System.Numerics;
using Robust.Shared.Map;
using Robust.Shared.Timing;

namespace Content.Shared._RuMC14.ZLevels.Shot;

public sealed class RuMCZShotSystem : EntitySystem
{
    [Dependency] private IGameTiming _timing = default!;
    [Dependency] private SharedTransformSystem _transform = default!;

    private EntityQuery<RuMCZProjectileVisualFadeComponent> _fadeQuery;

    public override void Initialize()
    {
        base.Initialize();

        _fadeQuery = GetEntityQuery<RuMCZProjectileVisualFadeComponent>();
    }

    /// <summary>
    /// Projectiles shot to another level keep their sprite offset only at the start of the path.
    /// </summary>
    public void Apply(List<EntityUid>? projectiles, Vector2 visualOffset, EntityCoordinates from, EntityCoordinates to)
    {
        if (projectiles == null || visualOffset.LengthSquared() <= 0.001f)
            return;

        var start = _transform.ToMapCoordinates(from).Position;
        var length = Vector2.Distance(start, _transform.ToMapCoordinates(to).Position);
        foreach (var projectile in projectiles)
        {
            Set(projectile, start, length);
        }
    }

    // same for a single projectile with map coordinates
    public void Apply(EntityUid projectile, Vector2 visualOffset, MapCoordinates from, MapCoordinates to)
    {
        if (visualOffset.LengthSquared() > 0.001f)
            Set(projectile, from.Position, Vector2.Distance(from.Position, to.Position));
    }

    private void Set(EntityUid projectile, Vector2 start, float length)
    {
        // server state brings it over for server-owned projectiles
        if (_timing.InPrediction && !IsClientSide(projectile))
            return;

        var fade = EnsureComp<RuMCZProjectileVisualFadeComponent>(projectile);
        fade.Start = start;
        fade.Length = length;
        Dirty(projectile, fade);
    }

    /// <summary>
    /// How much of the sprite offset is left, from 1 at the spawn point to 0 at the aimed point.
    /// </summary>
    public float GetFactor(EntityUid projectile, TransformComponent xform)
    {
        if (!_fadeQuery.TryComp(projectile, out var fade))
            return 1f;

        if (fade.Length <= 0.01f)
            return 0f;

        var travelled = Vector2.Distance(_transform.GetWorldPosition(xform), fade.Start);
        return Math.Clamp(1f - travelled / fade.Length, 0f, 1f);
    }
}
