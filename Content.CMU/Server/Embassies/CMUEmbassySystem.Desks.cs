using Content.Shared.CMU14.Ambassador;
using Content.Shared.CMU14.ColonyEconomy;
using Content.Shared.CMU14.WorldMarket;
using Content.Shared.Mind.Components;
using Content.Shared.Verbs;
using Robust.Shared.Player;
using static Content.Server.CMU14.Embassies.CMUEmbassyRegister;

namespace Content.Server.CMU14.Embassies;

public sealed class CMUHospitalCompletedEvent(CityProject project, string city) : EntityEventArgs
{
    public readonly CityProject Project = project;
    public readonly string City = city;
}

public sealed partial class CMUEmbassySystem
{
    private TimeSpan _nextCheck;
    private TimeSpan _lastMedical;
    private TimeSpan _lastFreight;

    private static bool? Department(DepartmentConsoleComponent console) => console.DepartmentId?.Id switch
    {
        "AU14DepartmentLabor" => false,
        "AU14DepartmentColonyMedical" => true,
        _ => null,
    };

    private static bool? Staff(string? job) => job switch
    {
        "AU14JobCivilianFreightSystemsSpecialist" or "AU14JobCivilianForeman" => false,
        "AU14JobCivilianNurse" or "AU14JobCivilianPhysician" or "AU14JobCivilianHeadPhysician" => true,
        _ => null,
    };

    private void OnHospital(CMUHospitalCompletedEvent ev)
    {
        var freight = false;
        var medical = false;
        var query = EntityQueryEnumerator<DepartmentConsoleComponent>();
        while (query.MoveNext(out _, out var desk))
        {
            medical |= Department(desk) == true;
            freight |= Department(desk) == false;
            if (medical && freight)
            {
                _book.Register(ev.Project, ev.City, _time.CurTime);
                return;
            }
        }
    }

    public override void Update(float frameTime)
    {
        base.Update(frameTime);
        var now = _time.CurTime;
        if (now < _nextCheck || _book.Shipments.Count == 0 || !_book.Shipments[^1].Open(now))
            return;

        _nextCheck = now + TimeSpan.FromSeconds(5);
        CheckStaff(now);
    }

    private void CheckStaff(TimeSpan now)
    {
        var query = EntityQueryEnumerator<ActorComponent, MindContainerComponent>();
        while (query.MoveNext(out var uid, out _, out var container))
        {
            if (container.Mind == null || !_mobs.IsAlive(uid))
                continue;

            switch (Staff(Job(uid)))
            {
                case true: _lastMedical = now; break;
                case false: _lastFreight = now; break;
            }
        }
    }

    private bool CanArchive(Shipment row, bool medical, string mission) =>
        row.CanArchive(medical, mission, _time.CurTime, _lastMedical, _lastFreight);

    private void Summary(EntityUid user)
    {
        var lines = new List<string>();
        foreach (var row in _book.Shipments)
        {
            if (row.Open(_time.CurTime) && !lines.Contains(row.City))
                lines.Add(row.City);
        }

        _popup.PopupEntity(lines.Count == 0 ? Loc.GetString("cmu-copy-empty") :
            Loc.GetString("cmu-copy-summary", ("cities", string.Join(", ", lines))), user, user);
    }

    // When both desks are empty the payer decides whether to release the missing
    // specification. Only the payer sees this verb, and only for its own project.
    private void OnSponsor(Entity<AmbassadorConsoleComponent> ent, ref GetVerbsEvent<Verb> args)
    {
        var user = args.User;
        if (!args.CanAccess || !args.CanInteract || !args.CanComplexInteract || args.Hands == null ||
            Transform(ent.Owner).GridUid == null || !_power.IsPowered(ent.Owner) || !_mobs.IsAlive(user))
            return;

        var code = MetaData(ent.Owner).EntityPrototype?.ID switch
        {
            "AU14AmbassadorConsoleUPP" => "UPP",
            "AU14AmbassadorConsoleUA" => "UA",
            "AU14AmbassadorConsoleTWE" => "TWE",
            "AU14AmbassadorConsoleIS" => "ICSC",
            "AU14AmbassadorConsoleCCA" => "CCA",
            _ => null,
        };
        if (code == null || Job(user) != "AU14JobCivilianAmbassador" + code ||
            !_inventory.TryGetSlotEntity(user, "id", out var card) || card is not { } id ||
            MetaData(id).EntityPrototype?.ID != "AU14IDCard" + code + "Ambassador")
            return;

        foreach (var row in _book.Shipments)
        {
            if (row.Payer != ent.Comp.FactionName || !CanRelease(row))
                continue;

            Add(ref args, Loc.GetString("cmu-copy-release", ("id", row.Number), ("city", row.City)), () =>
            {
                CheckStaff(_time.CurTime);
                if (!CanRelease(row))
                    return;

                row.Medicine.Printed = true;
                row.Medicine.Requests.Clear();
                Print(user, row, true);
            });
        }
    }

    private bool CanRelease(Shipment row)
    {
        var now = _time.CurTime;
        return row.Open(now) && !row.Medicine.Printed && now - row.Created >= TimeSpan.FromSeconds(90) &&
            row.Medicine.Archived.Count == 0 && row.Medicine.Denied.Count == 0 && now - _lastMedical >= TimeSpan.FromSeconds(90) &&
            now - _lastFreight >= TimeSpan.FromSeconds(90);
    }

    private void OnDesk(Entity<DepartmentConsoleComponent> ent, ref GetVerbsEvent<Verb> args)
    {
        var user = args.User;
        if (!args.CanAccess || !args.CanInteract || !args.CanComplexInteract || args.Hands == null ||
            Department(ent.Comp) is not { } medical || Transform(ent.Owner).GridUid == null ||
            !_power.IsPowered(ent.Owner) || !_mobs.IsAlive(user))
            return;

        ContactVerbs(ref args);
        var staff = Staff(Job(user)) == medical;
        var mission = Mission(user);
        if (!staff && mission == null)
            return;

        foreach (var row in _book.Shipments)
        {
            var desk = row.Desk(medical);
            if (!row.Open(_time.CurTime))
                continue;

            if (mission != null && (desk.Denied.Contains(mission) || desk.Requests.Contains(mission)))
            {
                var status = desk.Denied.Contains(mission) ? "cmu-copy-refused" : "cmu-copy-waiting";
                Add(ref args, Loc.GetString(status, ("id", row.Number)), () => Summary(user));
            }

            if (desk.Printed)
                continue;

            if (staff)
            {
                Add(ref args, Loc.GetString("cmu-copy-print", ("id", row.Number), ("count", desk.Requests.Count)), () =>
                {
                    if (!row.Open(_time.CurTime) || desk.Printed || Staff(Job(user)) != medical)
                        return;

                    desk.Printed = true;
                    desk.Requests.Clear();
                    Print(user, row, medical);
                });

                if (desk.Requests.Count != 0)
                {
                    Add(ref args, Loc.GetString("cmu-copy-deny", ("id", row.Number)), () =>
                    {
                        desk.Denied.UnionWith(desk.Requests);
                        desk.Requests.Clear();
                        Tell(user, "cmu-copy-rejected");
                    });
                }
            }
            else if (mission != null)
            {
                if (CanArchive(row, medical, mission))
                {
                    Add(ref args, Loc.GetString("cmu-copy-archive", ("id", row.Number)), () =>
                    {
                        CheckStaff(_time.CurTime);
                        if (Mission(user) != mission || !CanArchive(row, medical, mission))
                            return;

                        desk.Archived.Add(mission);
                        desk.Requests.Remove(mission);
                        Print(user, row, medical);
                    });
                }
                else if (!row.Applied.Contains(mission))
                {
                    Add(ref args, Loc.GetString("cmu-copy-request", ("id", row.Number)), () =>
                    {
                        if (Mission(user) == mission)
                            Tell(user, _book.Request(row, medical, mission, _time.CurTime)
                                ? "cmu-copy-requested" : "cmu-copy-busy");
                    });
                }
            }
        }
    }
}
