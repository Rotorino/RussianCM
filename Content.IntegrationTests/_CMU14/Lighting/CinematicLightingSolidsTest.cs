using Content.Client.CMU14.Lighting;
using Content.IntegrationTests.Fixtures;
using Content.Shared._RMC14.Entrenching;
using SolidPart = Content.Client.CMU14.Lighting.CinematicContactRenderer.SolidPart;

namespace Content.IntegrationTests.CMU14.Lighting;

[TestFixture]
public sealed class CinematicLightingSolidsTest : GameTest
{
    [Test]
    public async Task SolidsPreserveSupportsOpeningsAndWorldFacing()
    {
        var map = await Pair.CreateTestMap();
        var props = new Dictionary<string, NetEntity>();
        await Server.WaitPost(() =>
        {
            Server.PlayerMan.SetAttachedEntity(ServerSession!, map.Grid.Owner);
            string[] prototypes =
            [
                "CMTable", "CMChair", "CMChairFolded", "CMChairWoodWings", "CMRack",
                "RMCBarrelRed", "RMCTankReagentFuel", "RMCCrateLarge", "RMCBarricadeHandrail",
                "CMBarricadeMetal", "RMCWeaponRifleM54C", "CMMobRat"
            ];
            foreach (var id in prototypes)
                props.Add(id, SEntMan.GetNetEntity(SEntMan.SpawnEntity(id, map.GridCoords)));
        });
        await Pair.RunUntilSynced();
        await Client.WaitAssertion(() =>
        {
            var table = Parts("CMTable");
            Assert.That(table, Has.Length.EqualTo(5));
            Assert.That(table.Count(p => p.Min.Z == 0f), Is.EqualTo(4));
            Assert.That(table.Any(p => Contains(p, new Vector3(0f, 0f, 0.2f))), Is.False);
            Assert.That(table.Any(p => Contains(p, new Vector3(0f, 0f, 0.7f))), Is.True);
            Assert.That(Parts("CMRack"), Has.Length.EqualTo(7));
            Assert.That(Parts("CMChairWoodWings"), Has.Length.EqualTo(8));
            Assert.That(Parts("CMChairWoodWings", capacity: 7), Is.Empty, "Avoid a partial assembly.");

            // The chair back points north at rest. Positive quarter turns take it west.
            Assert.That(Parts("CMChair").MaxBy(p => p.Max.Z).Min.Y, Is.Positive);
            Assert.That(Parts("CMChair", 90).MaxBy(p => p.Max.Z).Max.X, Is.Negative);
            Assert.That(Parts("CMChair", 180).MaxBy(p => p.Max.Z).Max.Y, Is.Negative);
            Assert.That(Parts("CMChair", -90).MaxBy(p => p.Max.Z).Min.X, Is.Positive);
            Assert.That(Parts("CMChair", 80), Is.EqualTo(Parts("CMChair", 90)));

            var rail = Parts("RMCBarricadeHandrail");
            Assert.That(rail.Count(p => p.Min.Z == 0f), Is.EqualTo(2));
            Assert.That(rail.Select(p => p.Max.Y), Is.All.LessThan(-0.25f));
            Assert.That(Parts("RMCBarricadeHandrail", 90).Select(p => p.Min.X), Is.All.GreaterThan(0.25f));
            var gap = new Vector3(0f, -0.375f, 0.4f);
            Assert.That(rail.Any(p => Contains(p, gap)), Is.False);
            Assert.That(rail.Any(p => Contains(p, gap with { Z = 0.58f })), Is.True);
            Assert.That(Parts("CMBarricadeMetal").Any(p => Contains(p, gap)), Is.True);

            var drum = Parts("RMCBarrelRed").Single();
            Assert.That(drum.Round, Is.True);
            Assert.That(drum.Max.X - drum.Min.X, Is.EqualTo(drum.Max.Y - drum.Min.Y));
            var tank = Parts("RMCTankReagentFuel").Single();
            Assert.That(tank.Round, Is.False);
            Assert.That(tank.Max.X, Is.GreaterThan(drum.Max.X));
            Assert.That(Parts("RMCCrateLarge").Single().Round, Is.False);
            Assert.That(Parts("CMChairFolded"), Is.Empty);
            Assert.That(Parts("RMCWeaponRifleM54C"), Is.Empty);
            Assert.That(Parts("CMMobRat"), Is.Empty);

            SolidPart[] Parts(string id, int degrees = 0, int capacity = 8)
            {
                var uid = CEntMan.GetEntity(props[id]);
                var rail = CEntMan.HasComponent<BarricadeComponent>(uid);
                var profile = CinematicContactRenderer.GroundProfile(CEntMan, uid, Vector2.One, rail);
                var buffer = new SolidPart[capacity];
                var count = CinematicContactRenderer.GetSolids(CEntMan, uid, Angle.FromDegrees(degrees),
                    rail, profile.Height, profile.Base, buffer);
                var result = buffer[..count];
                if (count > 0)
                {
                    Assert.That(result.Min(p => p.Min.Z), Is.Zero, id);
                    Assert.That(result.Max(p => p.Max.Z), Is.EqualTo(profile.Height).Within(0.0001f), id);
                    Assert.That(result.All(p => p.Min.X < p.Max.X && p.Min.Y < p.Max.Y && p.Min.Z < p.Max.Z), Is.True, id);
                }
                return result;
            }
        });
        await Server.WaitPost(() =>
        {
            foreach (var id in props.Values)
                SEntMan.DeleteEntity(SEntMan.GetEntity(id));
            Server.PlayerMan.SetAttachedEntity(ServerSession!, null);
        });
    }

    [Test]
    public async Task GroundVehiclesAndPropsRetainTheirContactPoints()
    {
        var map = await Pair.CreateTestMap();
        var props = new Dictionary<string, NetEntity>();
        await Server.WaitPost(() =>
        {
            Server.PlayerMan.SetAttachedEntity(ServerSession!, map.Grid.Owner);
            var maps = Server.System<SharedMapSystem>();
            for (var x = -6; x <= 6; x++)
            for (var y = -6; y <= 3; y++)
                maps.SetTile(map.Grid, new Vector2i(x, y), map.Tile.Tile);

            Spawn("VehicleTank", -4f, 0f);
            Spawn("VehicleHumvee", 4f, 0f);
            Spawn("CMUVehicleJeepCargo", 0f, -4f);
            Spawn("RMCTrafficLight", 0f, 0f);
            Spawn("RMCStreetlight", 1f, 0f);
            Spawn("CMUPoolTable", 0f, 2f);
            Spawn("RMCAutomatedPersonalUniformCloset", -1f, 0f);

            void Spawn(string id, float x, float y)
            {
                var uid = SEntMan.SpawnEntity(id, map.GridCoords.Offset(new Vector2(x + 0.5f, y + 0.5f)));
                props.Add(id, SEntMan.GetNetEntity(uid));
            }
        });
        await Pair.RunUntilSynced();
        await Client.WaitAssertion(() =>
        {
            var tank = Shape("VehicleTank");
            var truck = Shape("VehicleHumvee");
            var jeep = Shape("CMUVehicleJeepCargo");
            Assert.That(tank.Count(p => p.Min.Z == 0f), Is.EqualTo(2));
            Assert.That(truck.Count(p => p.Min.Z == 0f), Is.EqualTo(4));
            Assert.That(jeep.Count(p => p.Min.Z == 0f), Is.EqualTo(4));
            Assert.That(tank.Any(p => Contains(p, Vector3.Zero)), Is.False);
            Assert.That(truck.Any(p => Contains(p, Vector3.Zero)), Is.False);
            Assert.That(tank.Max(p => p.Max.Z), Is.GreaterThan(truck.Max(p => p.Max.Z)));
            Assert.That(truck.Max(p => p.Max.Z), Is.GreaterThan(jeep.Max(p => p.Max.Z)));
            Assert.That(CinematicContactRenderer.UsesLocalAxes(CEntMan, CEntMan.GetEntity(props["VehicleTank"])), Is.True);
            Assert.That(Shape("VehicleTank", 67, true), Is.EqualTo(tank), "The shader rotates the local model.");
            Assert.That(Shape("VehicleTank", 90).Max(p => p.Max.X), Is.EqualTo(tank.Max(p => p.Max.Y)).Within(0.001f));

            var signal = Shape("RMCTrafficLight");
            var street = Shape("RMCStreetlight");
            Assert.That(signal.Count(p => p.Min.Z == 0f), Is.EqualTo(1));
            Assert.That(signal.Any(p => Contains(p, new Vector3(0.12f, 0f, 0.8f))), Is.False);
            Assert.That(signal.Any(p => Contains(p, new Vector3(0.12f, 0f, 1.6f))), Is.True);
            Assert.That(street.Max(p => p.Max.X), Is.GreaterThan(signal.Max(p => p.Max.X)));
            var pool = Shape("CMUPoolTable");
            Assert.That(pool.Count(p => p.Min.Z == 0f), Is.EqualTo(4));
            Assert.That(pool.Max(p => p.Max.X), Is.GreaterThan(1.2f));
            Assert.That(pool.Any(p => Contains(p, new Vector3(0f, 0f, 0.2f))), Is.False);
            var vendor = Shape("RMCAutomatedPersonalUniformCloset");
            Assert.That(vendor.MaxBy(p => p.Max.Z).Max.X, Is.GreaterThan(vendor.MinBy(p => p.Min.Z).Max.X));

            SolidPart[] Shape(string id, int degrees = 0, bool local = false)
            {
                var uid = CEntMan.GetEntity(props[id]);
                var profile = CinematicContactRenderer.GroundProfile(CEntMan, uid, Vector2.One, false);
                var buffer = new SolidPart[8];
                var count = CinematicContactRenderer.GetSolids(CEntMan, uid, Angle.FromDegrees(degrees),
                    false, profile.Height, profile.Base, buffer, localVehicle: local);
                Assert.That(count, Is.InRange(2, 8), id);
                var result = buffer[..count];
                Assert.That(result.Min(p => p.Min.Z), Is.Zero, id);
                Assert.That(result.Max(p => p.Max.Z), Is.EqualTo(profile.Height).Within(0.0001f), id);
                Assert.That(result.All(p => p.Min.X < p.Max.X && p.Min.Y < p.Max.Y && p.Min.Z < p.Max.Z), Is.True, id);
                return result;
            }
        });
        await Server.WaitPost(() =>
        {
            foreach (var id in props.Values)
                SEntMan.DeleteEntity(SEntMan.GetEntity(id));
            Server.PlayerMan.SetAttachedEntity(ServerSession!, null);
        });
    }

    private static bool Contains(SolidPart part, Vector3 p) =>
        p.X >= part.Min.X && p.X <= part.Max.X && p.Y >= part.Min.Y && p.Y <= part.Max.Y &&
        p.Z >= part.Min.Z && p.Z <= part.Max.Z;
}
