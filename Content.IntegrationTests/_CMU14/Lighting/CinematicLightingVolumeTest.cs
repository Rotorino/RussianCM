using Content.Client.CMU14.Lighting;
using Content.IntegrationTests.Fixtures;
using Content.Shared._RMC14.Entrenching;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.Lighting;

[TestFixture]
public sealed class CinematicLightingVolumeTest : GameTest
{
    [Test]
    public async Task FloorProfilesDistinguishObjectsWithEquallyPaddedFrames()
    {
        var map = await Pair.CreateTestMap();
        var props = new Dictionary<string, NetEntity>();
        await Server.WaitPost(() =>
        {
            Server.PlayerMan.SetAttachedEntity(ServerSession!, map.Grid.Owner);
            string[] prototypes =
            [
                "RMCBarrelRed", "CMUBarrelBrown", "RMCTankReagentFuel", "RMCTankReagentWater",
                "CMChair", "CMChairFolded", "CMTable", "CMRack", "CMBarricadeMetal",
                "RMCBarricadeHybrisaPlasticRoadBarrierBlue", "RMCWeaponRifleM54C", "CMWeaponPistolM1984Empty"
            ];
            foreach (var id in prototypes)
                props.Add(id, SEntMan.GetNetEntity(SEntMan.SpawnEntity(id, map.GridCoords)));
        });
        await Pair.RunUntilSynced();
        await Client.WaitAssertion(() =>
        {
            var sprites = CEntMan.System<SpriteSystem>();
            var drum = Profile("RMCBarrelRed");
            var tank = Profile("RMCTankReagentFuel");
            var chair = Profile("CMChair");
            var table = Profile("CMTable");
            var shelf = Profile("CMRack");
            var barrier = Profile("CMBarricadeMetal");
            var rail = Profile("RMCBarricadeHybrisaPlasticRoadBarrierBlue");
            var rifle = Profile("RMCWeaponRifleM54C");
            var pistol = Profile("CMWeaponPistolM1984Empty");

            Assert.That(Profile("CMUBarrelBrown"), Is.EqualTo(drum), "A reskin should keep its parent's volume.");
            Assert.That(Profile("RMCTankReagentWater"), Is.EqualTo(tank));
            Assert.That(tank.Base.X, Is.GreaterThan(drum.Base.X));
            Assert.That(tank.Density, Is.GreaterThan(drum.Density));
            Assert.That(table.Base.X, Is.GreaterThan(chair.Base.X));
            Assert.That(shelf.Reach, Is.GreaterThan(table.Reach));
            Assert.That(chair.Reach, Is.GreaterThan(Profile("CMChairFolded").Reach));
            Assert.That(rail.Density, Is.LessThan(barrier.Density));
            Assert.That(rail.Base.Y, Is.LessThan(barrier.Base.Y));
            Assert.That(rifle.Reach, Is.GreaterThan(pistol.Reach).And.LessThan(rail.Reach));
            Assert.That(rifle.Density, Is.LessThan(chair.Density));

            CinematicContactRenderer.GroundVolume Profile(string id)
            {
                var uid = CEntMan.GetEntity(props[id]);
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var frame = sprites.GetLocalBounds((uid, sprite)).Size;
                return CinematicContactRenderer.GroundProfile(CEntMan, uid, frame,
                    CEntMan.HasComponent<BarricadeComponent>(uid));
            }
        });
        await Server.WaitPost(() =>
        {
            foreach (var id in props.Values)
                SEntMan.DeleteEntity(SEntMan.GetEntity(id));
            Server.PlayerMan.SetAttachedEntity(ServerSession!, null);
        });
    }
}
