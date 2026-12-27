using Content.IntegrationTests.Tests.Atmos;
using Content.Server.Atmos.Components;
using Content.Server.Atmos.EntitySystems;
using Content.Shared.Atmos;
using Content.Shared.Atmos.Components;
using Content.Shared.CCVar;
using Content.Shared.Tests;
using Robust.Shared.Physics.Components;
using Robust.Shared.Physics.Systems;

namespace Content.IntegrationTests.CMU14.Atmos;

public sealed class CMUAtmosMomentumTest : AtmosTest
{
    protected override ResPath? TestMapPath => new("Maps/Test/Atmospherics/tile_atmosphere_test_room.yml");

    [TestCase(false)]
    [TestCase(true)]
    public async Task BreachVentsWithoutMovingGridOrOccupants(bool moving)
    {
        // Older server configs enabled both kinds of atmospheric impulse.
        await OverrideCVar(Side.Server, CCVars.AtmosGridImpulse, true);
        await OverrideCVar(Side.Server, CCVars.SpaceWind, true);
        await OverrideCVar(Side.Server, CCVars.AtmosSpacingEscapeRatio, 1f);
        await Server.WaitAssertion(() =>
        {
            var grid = ProcessEnt.Owner;
            var body = SComp<PhysicsComponent>(grid);
            Assert.That(body.BodyType, Is.EqualTo(BodyType.Dynamic));
            SAtmos.RunProcessingFull(ProcessEnt, grid, SAtmos.AtmosTickRate);
            foreach (var tile in RelevantAtmos.Comp.Tiles.Values)
            {
                if (tile.Air is not { Immutable: false } air)
                    continue;

                air.Temperature = Atmospherics.T20C;
                // Exceed the old space wind throw threshold even on a single tile.
                SetTilePressure(tile, 3000f);
            }

            var markers = SEntMan.AllEntities<TestMarkerComponent>();
            Assert.That(GetMarker(markers, "wall", out var breach), Is.True);
            var wall = Server.System<SharedMapSystem>()
                .GetAnchoredEntities(MapData.Grid, SComp<TransformComponent>(breach).Coordinates)
                .Single(uid => SEntMan.HasComponent<AirtightComponent>(uid));
            var person = SEntMan.SpawnAttachedTo("CMMobHuman", new EntityCoordinates(grid, 1.5f, -1.5f));
            var wrench = SEntMan.SpawnAttachedTo("Wrench", new EntityCoordinates(grid, 2.5f, -1.5f));
            SEntMan.EnsureComponent<MovedByPressureComponent>(person).Enabled = true;
            var velocity = moving ? new Vector2(3, 12) : Vector2.Zero;
            var spin = moving ? 0.25f : 0f;
            var physics = Server.System<SharedPhysicsSystem>();
            physics.SetLinearVelocity(grid, velocity);
            physics.SetAngularVelocity(grid, spin);
            var before = GetGridMoles(RelevantAtmos);

            SEntMan.DeleteEntity(wall);
            // Advance gas processing alone so friction and thrust can't mask impulses.
            for (var i = 0; i < 3; i++)
                SAtmos.RunProcessingFull(ProcessEnt, grid, SAtmos.AtmosTickRate);

            Assert.That(GetGridMoles(RelevantAtmos), Is.LessThan(before));
            Assert.Multiple(() =>
            {
                Assert.That(body.LinearVelocity, Is.EqualTo(velocity));
                Assert.That(body.AngularVelocity, Is.EqualTo(spin));
                Assert.That(SComp<PhysicsComponent>(person).LinearVelocity, Is.EqualTo(Vector2.Zero));
                Assert.That(SComp<PhysicsComponent>(wrench).LinearVelocity, Is.EqualTo(Vector2.Zero));
            });
        });
    }

    [Test]
    [EnsureCVar(Side.Server, typeof(CCVars), nameof(CCVars.SpaceWind), true)]
    [RunOnSide(Side.Server)]
    public void TankVentsWithoutRecoil()
    {
        var tank = SEntMan.SpawnAttachedTo("AirTankFilled", new EntityCoordinates(ProcessEnt.Owner, 2.5f, -1.5f));
        var gas = SComp<GasTankComponent>(tank);
        var body = SComp<PhysicsComponent>(tank);
        var before = gas.Air.Pressure;
        Server.System<GasTankSystem>().ToggleValve((tank, gas), true);
        // Vent enough gas in one update to pass the valve sound and recoil threshold.
        var update = new AtmosDeviceUpdateEvent(3f, null, null);
        SEntMan.EventBus.RaiseLocalEvent(tank, ref update);

        Assert.That(before - gas.Air.Pressure, Is.GreaterThan(21.3f));
        Assert.Multiple(() =>
        {
            Assert.That(body.LinearVelocity, Is.EqualTo(Vector2.Zero));
            Assert.That(body.AngularVelocity, Is.Zero);
        });
    }
}
