using Content.IntegrationTests.Fixtures;
using Content.Shared._RMC14.Stun;
using Content.Shared.Damage.Components;
using Robust.Shared.GameObjects;

namespace Content.IntegrationTests.CMU14.Lighting;

// CMU14 class: the combat demo gives its viewer Godmode before firing live projectiles.
[TestFixture]
public sealed class CinematicLightingGodmodeTest : GameTest
{
    [TestCase(true)]
    [TestCase(false)]
    public async Task ProjectileKnockoutRespectsGodmode(bool godmode)
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var marine = SEntMan.SpawnEntity("CMMobHuman", map.GridCoords);
            if (godmode)
                SEntMan.AddComponent<GodmodeComponent>(marine);

            // Exercise the same legacy status query as RMCKnockOutOnCollide.
            var stun = Server.System<RMCSizeStunSystem>();
            Assert.That(stun.TryKnockOut(marine, TimeSpan.FromSeconds(3)), Is.EqualTo(!godmode));
            Assert.That(stun.IsKnockedOut(marine), Is.EqualTo(!godmode));
        });
    }
}
