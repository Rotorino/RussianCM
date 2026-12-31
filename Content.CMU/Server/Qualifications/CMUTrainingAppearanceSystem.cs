using Content.Server._RMC14.Marines.Roles.Ranks;
using Content.Server._RuCM.Qualifications;
using Content.Server.Access.Systems;
using Content.Server.CMU14.Marines.Roles.Chevrons;
using Content.Server.CMU14.Round;
using Content.Server.Station.Systems;
using Content.Shared._RMC14.Marines;
using Content.Shared._RuCM.Qualifications;
using Content.Shared.GameTicking;
using Content.Shared.Hands.EntitySystems;
using Content.Shared.Inventory;
using Content.Shared.Roles;
using Robust.Shared.Prototypes;

namespace Content.Server.CMU14.Qualifications;

/// <summary>Equips native platoon training uniforms before the CMU rank insignia is attached.</summary>
public sealed class CMUTrainingAppearanceSystem : EntitySystem
{
    private static readonly EntProtoId InstructorKit = "CMUInstructorKit";

    [Dependency] private SharedHandsSystem _hands = default!;
    [Dependency] private IdCardSystem _cards = default!;
    [Dependency] private InventorySystem _inventory = default!;
    [Dependency] private PlatoonSpawnRuleSystem _platoons = default!;
    [Dependency] private QualificationSystem _qualifications = default!;
    [Dependency] private StationSpawningSystem _spawning = default!;

    public override void Initialize()
    {
        base.Initialize();
        SubscribeLocalEvent<PlayerSpawnCompleteEvent>(OnSpawnComplete,
            before: new[] { typeof(RankSystem), typeof(ChevronSystem) });
    }

    private void OnSpawnComplete(PlayerSpawnCompleteEvent ev)
    {
        if (ev.JobId == null || !_qualifications.IsInsurgency)
            return;

        var recruit = ev.JobId == GOVFORRecruitJob.Id;
        var instructor = QualificationRules.IsDrillInstructor(ev.JobId);
        if (!recruit && !instructor)
            return;

        var platoon = _platoons.SelectedGovforPlatoon;
        var gearId = recruit ? platoon?.RecruitGear : platoon?.InstructorGear;
        if (gearId is { } id && ProtoMan.TryIndex(id, out var gear))
        {
            // The profile and loadout have already been applied. Keep a selected hat, but replace
            // the initial generic uniform/boots with the selected platoon's unarmed training gear.
            var outfit = new StartingGearPrototype { Equipment = new(gear.Equipment) };
            foreach (var slot in gear.Equipment.Keys)
            {
                if (!_inventory.TryGetSlotEntity(ev.Mob, slot, out var old))
                    continue;
                if (slot == "head")
                {
                    outfit.Equipment.Remove(slot);
                    continue;
                }

                if (!_inventory.TryUnequip(ev.Mob, slot, force: true))
                {
                    outfit.Equipment.Remove(slot);
                    continue;
                }
                QueueDel(old.Value);
            }
            _spawning.EquipStartingGear(ev.Mob, outfit, raiseEvent: false);
        }

        if (!instructor || !ProtoMan.TryIndex<JobPrototype>(ev.JobId, out var job)
            || job.InstructorGrade is not { } grade)
            return;

        EnsureComp<CMUInstructorGradeComponent>(ev.Mob).Grade = grade;
        var prefix = EnsureComp<JobPrefixComponent>(ev.Mob);
        prefix.Prefix = grade.Prefix;
        Dirty(ev.Mob, prefix);

        // Platoon kits share the advisor's preset ID. Print the actual billet on that card.
        if (_inventory.TryGetSlotEntity(ev.Mob, "id", out var card))
            _cards.TryChangeJobTitle(card.Value, job.LocalizedName);

        var kit = SpawnAtPosition(InstructorKit, Transform(ev.Mob).Coordinates);
        _hands.TryPickupAnyHand(ev.Mob, kit, false);
    }
}
