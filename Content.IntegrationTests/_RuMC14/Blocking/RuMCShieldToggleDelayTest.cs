using Content.Shared.Blocking.Components;
using Content.Shared.DoAfter;
using Content.Shared.Hands.EntitySystems;
using Content.Shared.Toggleable;
using Robust.Shared.GameObjects;

namespace Content.IntegrationTests._RuMC14.Blocking;

[TestFixture]
public sealed class RuMCShieldToggleDelayTest
{
    [Test]
    public async Task ShieldRaisesAfterDoAfter()
    {
        await using var pair = await PoolManager.GetServerClient(new PoolSettings { Dirty = true });
        var map = await pair.CreateTestMap();
        var entities = pair.Server.EntMan;
        EntityUid user = default;
        BlockingComponent blocking = default!;

        await pair.Server.WaitAssertion(() =>
        {
            user = entities.SpawnEntity("CMMobHuman", map.GridCoords);
            var shield = entities.SpawnEntity("AU14BallisticShieldRMC", map.GridCoords);
            Assert.That(entities.System<SharedHandsSystem>().TryPickupAnyHand(user, shield, checkActionBlocker: false), Is.True);
            blocking = entities.GetComponent<BlockingComponent>(shield);

            var ev = new ToggleActionEvent { Performer = user };
            entities.EventBus.RaiseLocalEvent(shield, ev);

            Assert.That(ev.Handled, Is.True);
            Assert.That(blocking.IsRaised, Is.False, "The shield must not raise instantly.");
            Assert.That(entities.GetComponent<DoAfterComponent>(user).DoAfters, Has.Count.EqualTo(1));
        });

        await pair.RunSeconds(2);

        await pair.Server.WaitAssertion(() => Assert.That(blocking.IsRaised, Is.True));
        await pair.CleanReturnAsync();
    }
}
