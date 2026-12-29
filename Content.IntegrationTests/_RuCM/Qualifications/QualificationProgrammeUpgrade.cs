using System;
using System.Data.Common;
using Content.Server._RuCM.Qualifications;
using Content.Shared._RuCM.Qualifications;

namespace Content.IntegrationTests._RuCM.Qualifications;

// CMU14: exercise both real persistence adapters with the schema used just before the change.
internal static class QualificationProgrammeUpgrade
{
    public static async Task Check(IRuCMQualificationRepository repository, QualificationStore seed, DbCommand count)
    {
        Assert.That(await repository.Load(), Is.Null);
        var legacy = seed.Clone();
        legacy.Revision = 1;
        legacy.Migrations.Add("govfor-enlisted-and-squad-leader-v1");
        legacy.Definitions["enlisted"] = new() { Id = "enlisted", Name = "Enlisted" };
        legacy.Roles["rifleman"] = new() { JobId = "rifleman", MinimumLevel = (MilitaryLevel) 1 };
        legacy.Roles["medic"] = new()
        {
            JobId = "medic",
            MinimumLevel = (MilitaryLevel) 1,
            Professional = new() { "medical" },
        };
        await repository.Save(legacy, 0);
        Assert.That(await count.ExecuteScalarAsync(), Is.EqualTo(1L));

        var service = new QualificationService(repository);
        await service.Initialize(seed);
        var loaded = await repository.Load();
        Assert.That(loaded.Revision, Is.EqualTo(2));
        Assert.That(loaded.Definitions.Keys, Does.Not.Contain("enlisted"));
        Assert.That(loaded.Roles["rifleman"].MinimumLevel, Is.EqualTo(MilitaryLevel.None));
        Assert.That(loaded.Roles["medic"].Professional, Is.EquivalentTo(new[] { "medical" }));
        Assert.That(await count.ExecuteScalarAsync(), Is.EqualTo(0L));

        var restarted = new QualificationService(repository);
        await restarted.Initialize(seed);
        var novice = Guid.NewGuid();
        Assert.That(restarted.CanTakeJob(novice, "rifleman").Allowed, Is.True);
        Assert.That(restarted.CanTakeJob(novice, "medic").Allowed, Is.False);
        Assert.That((await repository.Load()).Revision, Is.EqualTo(loaded.Revision));
    }
}
