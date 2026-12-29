using Content.Server.Access.Systems;
using Content.Shared._RMC14.Marines.Squads;
using Content.Shared.CMU14.Threats.Mobs.CLF; // RuMC edit
using Content.Shared.GameTicking;
using Content.Shared.Inventory;
using Content.Shared.StationRecords;
using Content.Shared.StationRecords.Components;
using Content.Shared.StationRecords.Systems;

namespace Content.Server._RMC14.StationRecords.Systems;

public sealed partial class RMCStationRecordsSystem : EntitySystem
{
    [Dependency] private InventorySystem _inventory = default!;
    [Dependency] private StationRecordsSystem _record = default!;
    [Dependency] private IdCardSystem _idCard = default!;
    [Dependency] private SquadSystem _squad = default!;

    public override void Initialize()
    {
        base.Initialize();

        SubscribeLocalEvent<PlayerSpawnCompleteEvent>(OnPlayerSpawn, after: [typeof(StationRecordsSystem)]);
        SubscribeLocalEvent<SquadMemberAddedEvent>(OnSquadMemberAdded);
        SubscribeLocalEvent<SquadMemberRemovedEvent>(OnSquadMemberRemoved);
    }

    private void OnPlayerSpawn(PlayerSpawnCompleteEvent args)
    {
        if (!TryComp<StationRecordsComponent>(args.Station, out var stationRecords))
            return;
        if (!_inventory.TryGetSlotEntity(args.Mob, "id", out var idUid))
            return;
        if (!TryComp(idUid, out StationRecordKeyStorageComponent? keyStorage)
            || keyStorage.Key is not { } key)
            return;
        if (!_record.TryGetRecord<GeneralStationRecord>(key, out var generalRecord))
            return;

        if (string.IsNullOrEmpty(generalRecord.Fingerprint))
            generalRecord.Fingerprint = "none found";
        if (string.IsNullOrEmpty(generalRecord.DNA))
            generalRecord.DNA = "none found";

        if (_squad.TryGetMemberSquad(args.Mob, out var memberSquad) && !IsCell(memberSquad)) // RuMC edit
        {
            generalRecord.Squad = Name(memberSquad);
            generalRecord.SquadColor = memberSquad.Comp.Color;
        }

        _record.Synchronize(key);
    }

    // RuMC edit start
    private static bool IsCell(Entity<SquadTeamComponent> squad)
        => squad.Comp.Group == "CLF";
    // RuMC edit end

    private void OnSquadMemberAdded(ref SquadMemberAddedEvent ev)
    {
        // RuMC edit start: keep the cover record
        if (IsCell(ev.Squad))
            return;
        // RuMC edit end

        if (!_idCard.TryFindIdCard(ev.Member, out var idCard))
            return;
        if (!TryComp(idCard, out StationRecordKeyStorageComponent? keyStorage)
            || keyStorage.Key is not { } key)
            return;
        if (_record.TryGetRecord<GeneralStationRecord>(key, out var generalRecord))
        {
            generalRecord.Squad = Name(ev.Squad);
            generalRecord.SquadColor = ev.Squad.Comp.Color;
        }

        _record.Synchronize(key);
    }

    private void OnSquadMemberRemoved(ref SquadMemberRemovedEvent ev)
    {
        // RuMC edit start: keep the cover record when joining or leaving the cell
        if (_squad.TryGetMemberSquad(ev.Member, out var current) && IsCell(current))
            return;
        if (IsCell(ev.Squad) && !HasComp<CLFMemberComponent>(ev.Member))
            return;
        // RuMC edit end

        if (!_idCard.TryFindIdCard(ev.Member, out var idCard))
            return;
        if (!TryComp(idCard, out StationRecordKeyStorageComponent? keyStorage)
            || keyStorage.Key is not { } key)
            return;
        if (_record.TryGetRecord<GeneralStationRecord>(key, out var generalRecord))
        {
            generalRecord.Squad = null;
            generalRecord.SquadColor = null;
        }

        _record.Synchronize(key);
    }
}
