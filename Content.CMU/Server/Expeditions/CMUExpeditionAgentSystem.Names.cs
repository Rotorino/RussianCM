using Content.Shared._RMC14.IdentityManagement;
using Content.Shared.CMU14.Expeditions;
using Content.Shared.Dataset;
using Content.Shared.Humanoid;
using Content.Shared.Random.Helpers;
using Robust.Shared.Enums;
using Robust.Shared.Random;

namespace Content.Server.CMU14.Expeditions;

public sealed partial class CMUExpeditionAgentSystem
{
    [Dependency] private MetaDataSystem _metadata = default!;
    [Dependency] private NamingSystem _naming = default!;

    private void NameSoldier(EntityUid uid, string unit, HashSet<string> used)
    {
        var gender = Comp<HumanoidProfileComponent>(uid).Gender;
        var pool = unit switch
        {
            "upp" or "bear" => "UPP",
            "lacn" => "Latin",
            _ => null,
        };

        string PickName()
        {
            if (pool == null)
                return _naming.GetName("Human", gender);

            var first = gender == Gender.Female ? "AU14NamesFemaleFirst" : "AU14NamesMaleFirst";
            return Loc.GetString("namepreset-firstlast",
                ("first", _visionRandom.Pick(ProtoMan.Index<LocalizedDatasetPrototype>(first + pool))),
                ("last", _visionRandom.Pick(ProtoMan.Index<LocalizedDatasetPrototype>("AU14NamesLast" + pool))));
        }

        var name = PickName();
        for (var i = 0; i < 8 && used.Contains(name); i++)
            name = PickName();
        if (!used.Add(name))
        {
            name = $"{name} {used.Count + 1}";
            used.Add(name);
        }

        // The expedition prototypes force a generic label in chat and on examine, even after a rename.
        RemComp<FixedIdentityComponent>(uid);
        _metadata.SetEntityName(uid, unit == "none" ? name :
            Loc.GetString("cmu-ai-soldier", ("unit", CMUSquadNames.Label(unit)), ("name", name)));
    }
}
