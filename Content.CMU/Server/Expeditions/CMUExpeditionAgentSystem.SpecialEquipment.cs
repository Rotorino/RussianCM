using System.Linq;
using Content.Shared._RMC14.Attachable.Components;
using Content.Shared._RMC14.Attachable.Events;
using Content.Shared._RMC14.Attachable.Systems;
using Content.Shared._RMC14.Weapons.Ranged.IFF;
using Content.Shared.Tag;
using Content.Shared.Weapons.Ranged.Components;
using Robust.Shared.Physics.Components;
using Robust.Shared.Prototypes;
using Robust.Shared.Random;

namespace Content.Server.CMU14.Expeditions;

public sealed partial class CMUExpeditionAgentSystem
{
    [Dependency] private AttachableHolderSystem _weaponAttachments = default!;
    [Dependency] private GunIFFSystem _weaponIff = default!;
    private const string RailSlot = "rmc-aslot-rail";
    private static readonly ProtoId<TagPrototype> SmgTag = "RMCWeaponSMG";

    private void IssueRifleScopes(IReadOnlyList<EntityUid> members, IReadOnlyList<string>? kits)
    {
        // Some MAR40s roll a sight or harness at spawn. Count the whole rifle group,
        // then choose among free rails without displacing gear or editing custom primaries.
        var rifles = 0;
        var free = new List<(EntityUid User, Entity<AttachableHolderComponent> Gun)>();
        for (var i = 0; i < members.Count; i++)
        {
            var uid = members[i];
            var agent = Comp<CMUExpeditionAgentComponent>(uid);
            if (agent.CombatRole is not (CMUExpeditionCombatRole.Rifleman or CMUExpeditionCombatRole.Flanker)
                || agent.AntiVehicle || kits is { Count: > 0 } && kits[i].Split(',').Any(edit => edit.StartsWith("hand=", StringComparison.Ordinal))
                || !_guns.TryGetGun(uid, out var gun) || _tags.HasTag(gun, SmgTag)
                || !TryComp<AttachableHolderComponent>(gun, out var holder) || !_weaponAttachments.HasSlot((gun, holder), RailSlot))
                continue;

            rifles++;
            if (!_weaponAttachments.TryGetAttachable((gun, holder), RailSlot, out _))
                free.Add((uid, (gun.Owner, holder)));
        }

        var remaining = (rifles + _visionRandom.Next(10)) / 10;
        while (remaining > 0 && free.Count > 0)
        {
            var (user, weapon) = _visionRandom.PickAndTake(free);
            var scope = SpawnAtPosition("RMCAttachmentS42xTelescopicMiniscope", Transform(user).Coordinates);
            if (!_weaponAttachments.Attach(weapon, scope, user, RailSlot))
            {
                Del(scope);
                continue;
            }
            EnsureComp<CMUExpeditionWeaponComponent>(weapon.Owner).IssuedScope = scope;
            remaining--;
        }
    }

    private bool HasIssuedScope(EntityUid weapon) =>
        TryComp<CMUExpeditionWeaponComponent>(weapon, out var equipment) && equipment.IssuedScope is { } scope
        && TryComp<AttachableHolderComponent>(weapon, out var holder)
        && _weaponAttachments.TryGetAttachable((weapon, holder), RailSlot, out var mounted) && mounted.Owner == scope;

    private void ConfigureEquipment(EntityUid uid, CMUExpeditionAgentComponent agent, Entity<GunComponent> gun)
    {
        // The AI's volley controller limits rounds. Select an actual supported native mode;
        // bipod-granted modes appear only after its deployment do-after succeeds.
        if ((gun.Comp.AvailableModes & SelectiveFire.FullAuto) != 0 && gun.Comp.SelectedMode != SelectiveFire.FullAuto)
            _guns.SelectFire(gun, gun.Comp, SelectiveFire.FullAuto, uid);
        if (!TryComp<AttachableHolderComponent>(gun, out var holder))
            return;
        if (agent.ActiveBipod is { } previous &&
            (!TryComp<AttachableToggleableComponent>(previous, out var active) || !active.Active))
            agent.ActiveBipod = null;
        foreach (var slot in holder.Slots.Keys)
            if (_weaponAttachments.TryGetAttachable((gun, holder), slot, out var attachment) &&
                TryComp<AttachableToggleableComponent>(attachment, out var deployed) && deployed.Active &&
                deployed.InstantToggle == AttachableInstantToggleConditions.Brace && agent.ActiveBipod != attachment)
            {
                agent.ActiveBipod = attachment;
                agent.BipodsDeployed++;
                agent.WeaponDecision = "bipod-deployed";
            }
        if (agent.ActiveBipod != null || _timing.CurTime < agent.NextEquipmentAction)
            return;
        if (CommittedMovement(agent) || agent.SpacingDestination != null || agent.Action != null || agent.Treatment != null ||
            agent.PendingWeapon != null || agent.RushTarget != null || agent.FlareItem != null || agent.ScavengeTarget != null ||
            (agent.OrderedDestination != null || agent.TravelGoal != null) && !HasCoverCommitment(uid, agent, _timing.CurTime) ||
            agent.State is not (CMUExpeditionAgentState.Guard or CMUExpeditionAgentState.Watch or CMUExpeditionAgentState.Aim or
                CMUExpeditionAgentState.Engage or CMUExpeditionAgentState.HoldAngle or CMUExpeditionAgentState.Recover) ||
            TryComp<PhysicsComponent>(uid, out var body) && body.LinearVelocity.LengthSquared() > 0.01f ||
            _timing.CurTime - agent.LastHit < TimeSpan.FromSeconds(2) ||
            agent.Target is { } target && Visible(uid, target, 5))
            return;
        agent.NextEquipmentAction = _timing.CurTime + TimeSpan.FromSeconds(2);
        foreach (var slot in holder.Slots.Keys)
        {
            if (!_weaponAttachments.TryGetAttachable((gun, holder), slot, out var attachment) ||
                !TryComp<AttachableToggleableComponent>(attachment, out var toggle) || toggle.Active ||
                toggle.InstantToggle != AttachableInstantToggleConditions.Brace)
                continue;
            // A momentary pause between steps is not a firing position. Set up for
            // orders, supporting a mover or a protected lane with a distant contact.
            if (!agent.HoldPosition && !agent.Entrench && !HasCoverCommitment(uid, agent, _timing.CurTime) &&
                agent.Duty is not (CMUSquadDuty.Overwatch or CMUSquadDuty.RearGuard) &&
                (agent.Target == null || !ShelteredFromKnownThreats(uid, agent, Transform(uid).Coordinates)))
                continue;
            // Native deployment validates ownership/wielding, braces on suitable surfaces,
            // takes its normal time on the ground, and breaks when moving or turning away.
            var deploy = new AttachableToggleStartedEvent(gun, uid, slot);
            RaiseLocalEvent(attachment, ref deploy);
            agent.WeaponDecision = "bipod-deployment-requested";
        }
    }

    private bool IffPassesFriendly(EntityUid user, EntityUid weapon, EntityUid friendly)
    {
        if (!TryComp<CMUExpeditionWeaponRoleComponent>(weapon, out var role) || role.Rocket)
            return false;
        TryComp<GunIFFComponent>(weapon, out var gunIff);
        TryComp<GunAttachableIFFComponent>(weapon, out var attachmentIff);
        // An interlock prevents the trigger instead of allowing a projectile to pass through.
        // Match the final native AmmoShot handler, including attachment overrides and toggles.
        if (gunIff is { Enabled: false } || gunIff?.PreventFriendlyFire == true ||
            attachmentIff?.PreventFriendlyFire == true || gunIff == null && attachmentIff == null)
            return false;
        var source = attachmentIff != null || gunIff?.Intrinsic != true ? user : weapon;
        var factions = new HashSet<EntProtoId<IFFFactionComponent>>();
        if (!_weaponIff.TryGetFactions((source, null), factions))
            return false;
        foreach (var faction in factions)
            if (_weaponIff.IsInFaction(friendly, faction))
                return true;
        return false;
    }
}
