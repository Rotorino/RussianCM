using Content.Shared._RMC14.DonorGhosts;
using Content.Shared._RMC14.LinkAccount;
using Content.Shared.Administration;

namespace Content.IntegrationTests.CMU14.Ghost;

[TestFixture]
public sealed class CMUAdmiralGhostTest
{
    [Test]
    public async Task StaffAccessIsIndependentOfSponsorship()
    {
        await using var pair = await PoolManager.GetServerClient();
        var prototypes = pair.Server.ProtoMan;
        var topTier = new SharedRMCPatronTier(false, false, false, false, false, false, "Sponsor", 1);
        var admin = new AdminData { Active = true, Flags = AdminFlags.Admin };
        var host = new AdminData { Active = true, Flags = AdminFlags.Host };
        var staff = new AdminData { Active = true, Flags = AdminFlags.Staff };
        var inactive = new AdminData { Active = false, Flags = AdminFlags.Admin | AdminFlags.Host };

        foreach (var id in new[] { "CMUAdmiralIvory", "CMUAdmiralFlagship", "CMUAdmiralPolar", "CMUAdmiralVictory" })
        {
            var uniform = prototypes.Index<RMCDonorGhostPrototype>(id);
            Assert.That(uniform.HasAccess(null, admin), Is.True, id);
            Assert.That(uniform.HasAccess(null, host), Is.True, id);
            Assert.That(uniform.HasAccess(topTier), Is.False, id);
            Assert.That(uniform.HasAccess(topTier, staff), Is.False, id);
            Assert.That(uniform.HasAccess(topTier, inactive), Is.False, id);
        }

        var commander = prototypes.Index<RMCDonorGhostPrototype>("rmc-donor-ghost-commander");
        Assert.That(commander.HasAccess(null, admin), Is.False);
        Assert.That(commander.HasAccess(topTier), Is.True);
        Assert.That(prototypes.Index<RMCDonorGhostPrototype>("rmc-donor-ghost-classic").HasAccess(null), Is.True);
        await pair.CleanReturnAsync();
    }
}
