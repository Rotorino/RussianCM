using System;
using System.Numerics;
using Content.Shared._RMC14.Explosion;
using Content.Shared.Blocking.Components;
using Content.Shared.CMU14.Yautja;
using Content.Shared.Damage;
using Content.Shared.Damage.Systems;
using Content.Shared.DoAfter;
using Content.Shared.Projectiles;
using Robust.Shared.Map;
using Robust.Shared.Maths;

namespace Content.Shared.Blocking;

public sealed partial class BlockingSystem
{
    [Dependency] private SharedDoAfterSystem _rumcDoAfter = default!;

    // Shields check the epicenter
    private (EntityUid User, MapCoordinates Epicenter)? _rumcBlast;

    private void RuMCInitializeUser()
    {
        SubscribeLocalEvent<BlockingUserComponent, ExplosionDamagePreparingEvent>(OnRuMCExplosionPreparing);
        SubscribeLocalEvent<BlockingComponent, RuMCShieldToggleDoAfterEvent>(OnRuMCToggleDoAfter);
    }

    private bool RuMCTryDelayToggle(Entity<BlockingComponent> shield, EntityUid user)
    {
        if (shield.Comp.RuMCToggleDelay <= TimeSpan.Zero)
            return false;

        var ev = new RuMCShieldToggleDoAfterEvent { Raise = !shield.Comp.IsRaised };
        var doAfter = new DoAfterArgs(EntityManager, user, shield.Comp.RuMCToggleDelay, ev, shield, used: shield)
        {
            NeedHand = true,
            BreakOnHandChange = false,
        };
        _rumcDoAfter.TryStartDoAfter(doAfter);
        return true;
    }

    private void OnRuMCToggleDoAfter(Entity<BlockingComponent> shield, ref RuMCShieldToggleDoAfterEvent args)
    {
        if (args.Cancelled || args.Handled || !CanBlock(shield.AsNullable()))
            return;

        args.Handled = true;
        if (!args.Raise)
        {
            LowerShield(shield, args.User);
            return;
        }

        // Two delayed raises can be started at once
        foreach (var held in _handsSystem.EnumerateHeld(args.User))
        {
            if (held != shield.Owner && _blockQuery.TryComp(held, out var other) && other.IsRaised)
            {
                CantBlockError(args.User);
                return;
            }
        }

        RaiseShield(shield, args.User);
    }

    private void OnRuMCExplosionPreparing(Entity<BlockingUserComponent> entity, ref ExplosionDamagePreparingEvent args)
    {
        _rumcBlast = (entity, args.Epicenter);
    }

    /// <summary>Whether the damage comes from the side the shield holder is facing.</summary>
    private bool RuMCShieldCovers(EntityUid user, DamageModifyEvent args, YautjaSourceShieldBlockComponent? sourceBlock)
    {
        // Non-directional Yautja shields keep all-round cover
        if (sourceBlock != null &&
            sourceBlock.ShieldType is not (YautjaSourceShieldType.Directional or YautjaSourceShieldType.DirectionalTwoHands))
        {
            return true;
        }

        if (args.Impact.Delivery == DamageImpactDelivery.Explosion && _rumcBlast is { } blast && blast.User == user)
        {
            _rumcBlast = null;
            var position = _transformSystem.GetMapCoordinates(user);
            return position.MapId != blast.Epicenter.MapId ||
                   RuMCInShieldArc(user, blast.Epicenter.Position - position.Position);
        }

        // A projectile is judged by its flight, not by where its shooter stands
        if (args.Tool is { } tool && HasComp<ProjectileComponent>(tool))
        {
            var velocity = _physics.GetMapLinearVelocity(tool);
            if (velocity != Vector2.Zero)
                return RuMCInShieldArc(user, -velocity);
        }

        // Burning and bleeding have no source and go past the shield
        if (args.Origin is not { } attacker)
        {
            return args.Tool != null ||
                   args.Damage.DamageDict.ContainsKey("Blunt") ||
                   args.Damage.DamageDict.ContainsKey("Slash") ||
                   args.Damage.DamageDict.ContainsKey("Piercing");
        }

        if (TerminatingOrDeleted(attacker))
            return true;

        return IsShieldFacingAttacker(user, attacker);
    }

    private bool RuMCInShieldArc(EntityUid user, Vector2 direction)
    {
        if (direction.LengthSquared() <= 0.0001f ||
            !TryComp<BlockingUserComponent>(user, out var holder) ||
            !_blockQuery.TryComp(holder.BlockingItem, out var blocking))
        {
            return true;
        }

        // Slightly widened to keep the edge inside
        var minDot = MathF.Cos(MathHelper.DegreesToRadians(blocking.RuMCBlockArc / 2f)) - 0.001f;
        var forward = _transformSystem.GetWorldRotation(user).ToWorldVec();
        return Vector2.Dot(forward, Vector2.Normalize(direction)) >= minDot;
    }
}
