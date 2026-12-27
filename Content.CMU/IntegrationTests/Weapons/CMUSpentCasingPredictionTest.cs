using System.Numerics;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.Weapons.Ranged;
using Content.Shared.Stacks;
using Content.Shared.Weapons.Ranged.Components;
using Content.Shared.Weapons.Ranged.Systems;
using Robust.Shared.GameObjects;

namespace Content.IntegrationTests.CMU14.Weapons;

public sealed class CMUSpentCasingPredictionTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public async Task OnlyServerStripsStackFromEjectedShell()
    {
        var map = await Pair.CreateTestMap();
        NetEntity gunNet = default;
        NetEntity shellNet = default;
        await Server.WaitPost(() =>
        {
            var shooter = SSpawnAtPosition("CMMobHuman", map.GridCoords);
            Server.PlayerMan.SetAttachedEntity(ServerSession!, shooter);
            gunNet = SEntMan.GetNetEntity(SSpawnAtPosition("CMUWeaponRevolverLACNJudge", map.GridCoords));
            var shell = SSpawnAtPosition("CMShellShotgunBuckshot1", map.GridCoords);
            Server.System<SharedStackSystem>().SetCount((shell, SComp<StackComponent>(shell)), 1);
            shellNet = SEntMan.GetNetEntity(shell);
        });
        await Pair.RunUntilSynced();

        await Client.WaitAssertion(() =>
        {
            var gun = CEntMan.GetEntity(gunNet);
            var shell = CEntMan.GetEntity(shellNet);
            var stack = CEntMan.GetComponent<StackComponent>(shell);
            var ammo = CEntMan.GetComponent<CartridgeAmmoComponent>(shell);
            var from = CEntMan.GetComponent<TransformComponent>(gun).Coordinates;
            // Reach spent ejection even with projectile prediction disabled in the test client.
            ammo.Spent = true;
            Client.System<SharedGunSystem>().Shoot((gun, CEntMan.GetComponent<GunComponent>(gun)),
                [(shell, ammo)], from, from.Offset(Vector2.UnitX), out _);
            Assert.That(CEntMan.GetComponent<StackComponent>(shell), Is.SameAs(stack));
            Assert.That(Client.System<SharedStackSystem>().GetMaxCount(stack), Is.EqualTo(5));
            Assert.That(CEntMan.HasComponent<CMUSpentCasingComponent>(shell), Is.False);
        });

        await Server.WaitAssertion(() =>
        {
            var gun = SEntMan.GetEntity(gunNet);
            var shell = SEntMan.GetEntity(shellNet);
            var ammo = SComp<CartridgeAmmoComponent>(shell);
            Server.System<SharedGunSystem>().Shoot((gun, SComp<GunComponent>(gun)),
                [(shell, ammo)], map.GridCoords, map.GridCoords.Offset(Vector2.UnitX), out _);
            Assert.That(ammo.Spent, Is.True);
            Assert.That(SEntMan.HasComponent<CMUSpentCasingComponent>(shell), Is.True);
            Assert.That(SEntMan.HasComponent<StackComponent>(shell), Is.False);
        });
        await Pair.RunUntilSynced();
        await Client.WaitAssertion(() =>
        {
            var shell = CEntMan.GetEntity(shellNet);
            Assert.That(CEntMan.GetComponent<CartridgeAmmoComponent>(shell).Spent, Is.True);
            Assert.That(CEntMan.HasComponent<StackComponent>(shell), Is.False);
        });
    }
}
