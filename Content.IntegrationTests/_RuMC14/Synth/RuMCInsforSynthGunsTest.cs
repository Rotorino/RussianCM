using Content.Server.Mind;
using Content.Shared._RMC14.Synth;
using Content.Shared.Roles;
using Robust.Shared.GameObjects;

namespace Content.IntegrationTests._RuMC14.Synth;

[TestFixture]
public sealed class RuMCInsforSynthGunsTest
{
    private const string OtherAntagRole = "MindRoleCMULasalleHIG";

    [TestCase("MindRoleCLFSubvertedSynth")]
    [TestCase("MindRoleCLFRecruit")]
    public async Task InsforRecruitmentDoesNotGrantGuns(string recruitRole)
    {
        await using var pair = await PoolManager.GetServerClient();
        var map = await pair.CreateTestMap();
        var entities = pair.Server.EntMan;

        await pair.Server.WaitAssertion(() =>
        {
            var minds = entities.System<MindSystem>();
            var roles = entities.System<SharedRoleSystem>();
            var body = entities.SpawnEntity("CMMobHuman", map.GridCoords);
            var synth = entities.EnsureComponent<SynthComponent>(body);
            var mind = minds.CreateMind(null);
            minds.TransferTo(mind, body);

            roles.MindAddRole(mind, recruitRole, silent: true);
            Assert.That(synth.CanUseGuns, Is.False, "recruited synth cannot fire");

            roles.MindAddRole(mind, OtherAntagRole, silent: true);
            Assert.That(synth.CanUseGuns, Is.True, "another antagonist role still grants guns");

            roles.MindRemoveRole(mind.Owner, OtherAntagRole);
            Assert.That(synth.CanUseGuns, Is.False, "losing that role takes the guns back");
        });

        await pair.CleanReturnAsync();
    }
}
