using System;
using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.Lighting;
using Content.Client.CMU14.Lighting.Configuration;
using NUnit.Framework;
using Robust.Shared.Maths;
using static Content.Client.CMU14.Lighting.CinematicLightingGeometry;

namespace Content.Tests.Client.CMU14.Lighting;

[TestFixture]
public sealed class CinematicLightingGeometryTest
{
    [Test]
    public void SolidProjectionStartsAtTheFootAndShrinksOnAnElevatedReceiver()
    {
        var floor = SolidLength(3f, 1.2f);
        var desk = SolidLength(3f, 1.2f - 0.75f);
        Assert.That(desk, Is.GreaterThan(0f).And.LessThan(floor));
        Assert.That(SolidLength(3f, 0f), Is.Zero);
        Assert.That(SolidLength(0f, 1.2f), Is.Zero);
        Assert.That(SolidLength(8f, 1.2f), Is.GreaterThan(floor).And.LessThan(3f));
    }

    [TestCase(0, 1)]
    [TestCase(48, 1)]
    [TestCase(72, 1)]
    [TestCase(128, 1)]
    [TestCase(129, 2)]
    [TestCase(257, 3)]
    [TestCase(1025, 9)]
    public void AtlasGrowsInWholePagesWithoutChangingLocalCoordinates(int count, int pages)
    {
        Assert.That(CinematicContactRenderer.RequiredPages(count), Is.EqualTo(pages));
        var centers = new HashSet<Vector2>();
        for (var slot = 0; slot < CinematicContactRenderer.PageSize; slot++)
        {
            var center = CinematicContactRenderer.CellCenter(slot);
            Assert.That(centers.Add(center), Is.True);
            Assert.That(CinematicContactRenderer.CellCenter(slot + pages * CinematicContactRenderer.PageSize),
                Is.EqualTo(center));
        }
    }

    [TestCase(180, 0, true, false, 0)]
    [TestCase(180, 0, false, true, 0)]
    [TestCase(180, 30, true, true, -30)]
    [TestCase(180, 30, false, true, 0)]
    [TestCase(37, 0, false, false, 37)]
    public void ContactFollowsRenderedFeetInsteadOfEntityCardinal(double world, double eye,
        bool noRotation, bool snapCardinals, double expected)
    {
        Assert.That(RenderedRotation(Angle.FromDegrees(world), Angle.FromDegrees(eye), noRotation, snapCardinals)
            .Reduced().Theta, Is.EqualTo(Angle.FromDegrees(expected).Reduced().Theta).Within(0.000001));
    }

    [TestCase(0.02f, false)]
    [TestCase(0.5f, true)]
    public void OpticalReceiverCannotExitTheFarFaceOfAThinWall(float thickness, bool expected)
    {
        Edge[] edges =
        [
            new(new Vector2(1, 1), new Vector2(1, -1)),
            new(new Vector2(1 + thickness, -1), new Vector2(1 + thickness, 1)),
        ];
        Assert.That(ReceiverRouteIsSafe(new Vector2(0.95f, 0), new Vector2(1.25f, 0),
            Vector2.UnitY, 0.2f, edges), Is.EqualTo(expected));
    }

    [Test]
    public void OpticalReceiverRejectsAThinDiagonalWallAndAcceptsASolidTileSeam()
    {
        var rotation = Matrix3x2.CreateRotation(0.7f);
        Edge[] diagonal =
        [
            new(Vector2.Transform(new Vector2(1, 1), rotation), Vector2.Transform(new Vector2(1, -1), rotation)),
            new(Vector2.Transform(new Vector2(1.02f, -1), rotation), Vector2.Transform(new Vector2(1.02f, 1), rotation)),
        ];
        Assert.That(ReceiverRouteIsSafe(Vector2.Transform(new Vector2(0.95f, 0), rotation),
            Vector2.Transform(new Vector2(1.25f, 0), rotation), Vector2.TransformNormal(Vector2.UnitY, rotation),
            0.2f, diagonal), Is.False);
        Edge[] joined =
        [
            new(new Vector2(1, 1), new Vector2(1, -1)),
            new(new Vector2(1.1f, -1), new Vector2(1.1f, 1)),
            new(new Vector2(1.1f, 1), new Vector2(1.1f, -1)),
            new(new Vector2(2, -1), new Vector2(2, 1)),
        ];
        Assert.That(ReceiverRouteIsSafe(new Vector2(.95f, 0), new Vector2(1.25f, 0),
            Vector2.UnitY, .2f, joined), Is.True);
        Vector2[] polygon = [new(1, -1), new(2, -1), new(2, 1), new(1, 1)];
        Assert.That(PointInsidePolygon(new Vector2(1.5f, 0), polygon), Is.True);
        Assert.That(PointInsidePolygon(new Vector2(.95f, 0), polygon), Is.False);
    }

    [Test]
    public void DuplicateThinBlockersCannotCancelIntoAnOpticalOpening()
    {
        var front = new Edge(new Vector2(1, 1), new Vector2(1, -1));
        var back = new Edge(new Vector2(1.02f, -1), new Vector2(1.02f, 1));
        Assert.That(ReceiverRouteIsSafe(new Vector2(.95f, 0), new Vector2(1.25f, 0),
            Vector2.UnitY, .2f, [front, back, front, back]), Is.False);
    }

    [TestCase(0f, 0.8f, 0f)]
    [TestCase(0.5f, 0.8f, 0.4f)]
    [TestCase(1f, 0f, 0f)]
    [TestCase(4f, 0.8f, 0.8f)]
    public void UserAtmosphereControlAlsoAppliesToAuthoredRooms(float user, float room, float expected)
    {
        Assert.That(CinematicAtmosphereRenderer.CombineDensity(user, room), Is.EqualTo(expected).Within(0.0001f));
    }

    [TestCase(32f, 0f)]
    [TestCase(21f, 0.31f)]
    [TestCase(48f, -1.2f)]
    public void SnappedCornerRaysNeverDoubleLightAPixel(float scale, float angle)
    {
        var origin = new Vector2(226, -138.5f);
        Edge[] edges =
        [
            new(new Vector2(225, -143), new Vector2(225, -142)),
            new(new Vector2(225, -143), new Vector2(228, -143)),
            new(new Vector2(228, -143), new Vector2(228, -142)),
        ];
        var world = BuildMesh(edges, origin);
        var pixels = new List<Vector2>();
        for (var i = 0; i < 12; i++)
        {
            var transform = Matrix3x2.CreateTranslation(-origin) * Matrix3x2.CreateRotation(angle)
                * Matrix3x2.CreateScale(scale, -scale) * Matrix3x2.CreateTranslation(320 + i / 12f, 176);
            SnapFan(System.Runtime.InteropServices.CollectionsMarshal.AsSpan(world), transform, pixels);
            Assert.That(pixels.Count, Is.GreaterThan(4));
            Assert.That(pixels[1], Is.EqualTo(pixels[^1]));
            for (var j = 1; j < pixels.Count - 1; j++)
            {
                Assert.That(Cross(pixels[j] - pixels[0], pixels[j + 1] - pixels[0]), Is.LessThanOrEqualTo(0f),
                    "A folded triangle would add the same light more than once.");
            }
        }
    }

    [TestCase(0, 1)]
    [TestCase(0, -1)]
    [TestCase(1, 0)]
    [TestCase(-1, 0)]
    public void LampFacesItsRoomEvenWithAnAsymmetricOpening(float x, float y)
    {
        var facing = new Vector2(x, y);
        var center = new Vector2(124.5f, -33.5f);
        var point = center - facing * 0.495f;
        Assert.That(Facing(point, center, -facing), Is.EqualTo(facing));
        Assert.That(Facing(center, center, facing), Is.EqualTo(facing));
    }

    [TestCase(1, 0)]
    [TestCase(0, -1)]
    [TestCase(-0.6f, 0.8f)]
    public void ShadowFollowsLightKeepingFeetFixed(float x, float y)
    {
        var foot = new Vector2(226.5f, -140.93f);
        var away = new Vector2(x, y);
        var right = new Vector2(0.6f, -0.8f);
        var up = new Vector2(0.8f, 0.6f);
        var projection = ShadowProjection(foot, right, up, away, 1.2f);
        Assert.That(Vector2.Distance(Vector2.Transform(foot, projection), foot), Is.LessThan(0.0001f));
        Assert.That(Vector2.Distance(Vector2.Transform(foot + up, projection), foot + away * 1.2f), Is.LessThan(0.0001f));
        Assert.That(Vector2.TransformNormal(right, projection).Length(), Is.EqualTo(1f).Within(0.0001f));
    }

    [Test]
    public void FractionalPanMovesTheLightAndCornerByTheSamePixelCount()
    {
        var lamp = new Vector2(199.5f, -133.495f);
        var corner = new Vector2(201f, -135f);
        var basis = Matrix3x2.CreateScale(32, -32);
        var world = BuildMesh([new Edge(corner, corner + Vector2.UnitY)], lamp);
        var points = new List<Vector2>();
        SnapFan(System.Runtime.InteropServices.CollectionsMarshal.AsSpan(world), basis, points);
        Assert.That(points.Count, Is.GreaterThan(4));
        var origin = Vector2.Transform(lamp, basis);
        for (var k = 0; k < 40; k++)
        {
            var camera = FanCamera(basis * Matrix3x2.CreateTranslation(-origin + new Vector2(k * 0.07f, k * 0.03f)));
            var moved = Vector2.Transform(points[0], camera);
            Assert.That(Vector2.Distance(moved, new Vector2(k * 0.07f, k * 0.03f)), Is.LessThan(1.42f));
            foreach (var point in points)
            {
                var pixel = Vector2.Transform(point, camera);
                Assert.That(pixel.X, Is.EqualTo(MathF.Round(pixel.X)));
                Assert.That(pixel - moved, Is.EqualTo(point - points[0]));
            }
        }
    }

    [Test]
    public void ADisplayFadesBeforeTheBudgetSlotChangesHands()
    {
        Assert.That(BudgetGain(1f, 0), Is.EqualTo(1f));
        Assert.That(BudgetGain(1f, 1f), Is.Zero);
        Assert.That(BudgetGain(1f, 1.1f), Is.Zero);
        Assert.That(BudgetGain(1f, 0.99f), Is.LessThan(0.01f));
        Assert.That(BudgetGain(1f, 0.85f), Is.InRange(0.25f, 0.75f));
    }

    [Test]
    public void CrossingALampDoesNotMirrorTheSilhouette()
    {
        var above = Vector2.Normalize(new Vector2(1f, 0.001f));
        var below = Vector2.Normalize(new Vector2(1f, -0.001f));
        var left = ShadowProjection(Vector2.Zero, Vector2.UnitX, Vector2.UnitY, above, 1f);
        var right = ShadowProjection(Vector2.Zero, Vector2.UnitX, Vector2.UnitY, below, 1f);
        var hand = new Vector2(0.25f, 0.6f);
        Assert.That(Vector2.Distance(Vector2.Transform(hand, left), Vector2.Transform(hand, right)),
            Is.LessThan(0.01f), "A movement of a few pixels must not swap the two hands.");
    }

    [TestCase(0f, 1.8f)]
    [TestCase(0.42f, 0.42f)]
    [TestCase(0.075f, 0.075f)]
    public void ProjectionGrowsSmoothlyFromTheBaseWithoutCollapsingAtTheLightBoundary(float reach, float limit)
    {
        var previous = ShadowLength(0, 1, reach);
        Assert.That(previous, Is.Zero);
        for (var i = 1; i <= 700; i++)
        {
            var distance = i * 0.01f;
            var length = ShadowLength(distance, 1, reach);
            Assert.That(length, Is.InRange(previous, limit));
            Assert.That(length - previous, Is.LessThan(0.006f));
            previous = length;
        }
        Assert.That(ShadowWeight(5.99f * 5.99f, 6, 1), Is.LessThan(0.0001f));
        Assert.That(ShadowLength(5.99f, 1, reach), Is.GreaterThan(limit * 0.8f));
    }

    [Test]
    public void SecondLampFillsTheFirstShadowWithoutDoublingDarkness()
    {
        var near = ShadowWeight(4, 6, 1);
        var far = ShadowWeight(16, 6, 1);
        var alone = ShadowStrength(near, near, 0);
        var primary = ShadowStrength(near, near + far, 0);
        var secondary = ShadowStrength(far, near + far, 0);
        Assert.Multiple(() =>
        {
            Assert.That(primary, Is.LessThan(alone));
            Assert.That(secondary, Is.GreaterThan(0).And.LessThan(primary));
            Assert.That(primary + secondary, Is.LessThan(0.6f));
            Assert.That(ShadowStrength(near, 2 * near, 0), Is.InRange(alone * 0.45f, alone * 0.65f));
            Assert.That(ShadowWeight(1, 6, 0), Is.Zero);
            Assert.That(ShadowWeight(36, 6, 1), Is.Zero);
            Assert.That(ShadowWeight(49, 6, 1), Is.Zero);
        });
    }

    [Test]
    public void CrossingTwoEqualLightsContinuouslyTransfersDarkness()
    {
        var left = ShadowWeight(2.01f * 2.01f, 5f, 1f);
        var right = ShadowWeight(1.99f * 1.99f, 5f, 1f);
        Assert.That(ShadowStrength(left, left + right, 0),
            Is.EqualTo(ShadowStrength(right, left + right, 0)).Within(0.01f));
        var contested = ShadowStrength(left, 4 * left, left * 0.99f);
        Assert.That(contested, Is.Positive.And.LessThan(ShadowStrength(left, 4 * left, 0)));
        Assert.That(contested, Is.EqualTo(ShadowStrength(left, 4 * left, left)).Within(0.001f));
    }

    [Test]
    public void OffsetStreetlightTestsIncomingRaySeparatelyFromItsShadow()
    {
        var origin = new Vector2(1f, 0f);
        var wall = new Edge(new Vector2(0.5f, 0.38f), new Vector2(0.5f, 0.62f));
        Assert.That(ShadowReach(Vector2.UnitY, origin, origin, Vector2.UnitX, 1f, 0.12f, [wall]), Is.Zero);
        Assert.That(ShadowReach(Vector2.Zero, origin, origin, Vector2.UnitX, 1f, 0.12f, [wall]), Is.Positive);
    }

    [Test]
    public void ShadowStopsAtADoorAndCannotStartBehindIt()
    {
        var door = new Edge(new Vector2(1.5f, -1), new Vector2(1.5f, 1));
        Assert.That(ShadowReach(Vector2.Zero, Vector2.UnitX, Vector2.UnitX, Vector2.UnitX, 1f, 0.2f, [door]),
            Is.EqualTo(0.5f));
        Assert.That(ShadowReach(Vector2.Zero, Vector2.UnitX * 2f, Vector2.UnitX * 2f, Vector2.UnitX, 1f, 0.2f, [door]),
            Is.Zero);
    }

    [Test]
    public void SuspendedTubeHasNoBackFaceWithoutAnAdjacentWall()
    {
        var lamp = new Vector2(0, 0.005f);
        var tile = new Vector2(0, 0.5f);
        Assert.That(MountNormal(lamp, tile, []), Is.EqualTo(Vector2.Zero));
        Assert.That(MountNormal(lamp, tile, [new Edge(new Vector2(-1, 1), new Vector2(1, 1))]),
            Is.EqualTo(Vector2.Zero));
        Assert.That(MountNormal(lamp, tile, [new Edge(new Vector2(-1, 0), new Vector2(1, 0))]),
            Is.EqualTo(Vector2.UnitY));
    }

    [Test]
    public void WallLightRampsUpOnlyOnTheVisibleSideOfTheCorner()
    {
        var lamp = new Vector2(0.005f, 0);
        Vector2[] corners = [new(0, 0.5f), new(0, 2.5f)];
        var last = 0f;
        for (var i = -5; i <= 50; i++)
        {
            var value = WallVisibility(new Vector2(i * 0.02f, 4), lamp, Vector2.UnitX, corners);
            if (i <= 0)
                Assert.That(value, Is.Zero);
            Assert.That(value, Is.InRange(last, last + 0.12f));
            last = value;
        }
        Assert.That(last, Is.EqualTo(1f));
    }

    [Test]
    public void SideTubeRetainsItsSafeStripeAtAWallEnd()
    {
        Edge[] tile =
        [
            new(new Vector2(0, -0.5f), new Vector2(1, -0.5f)),
            new(new Vector2(1, -0.5f), new Vector2(1, 0.5f)),
            new(new Vector2(1, 0.5f), new Vector2(0, 0.5f)),
            new(new Vector2(0, 0.5f), new Vector2(0, -0.5f)),
        ];
        var origin = new Vector2(-0.005f, 0);
        Assert.That(ReceiverExtent(origin, new Vector2(0.20f, 0.20f), Vector2.UnitY, 0.28125f, tile),
            Is.EqualTo(0.28125f));
        Assert.That(ReceiverExtent(origin, new Vector2(0.20f, 0.32f), Vector2.UnitY, 0.28125f, tile), Is.Zero);
        Assert.That(ReceiverExtent(origin, new Vector2(0.20f, 0), Vector2.UnitY, 0.28125f, tile),
            Is.GreaterThan(0.28125f));
    }

    [Test]
    public void RayStopsAtTheFirstOpaqueSurface()
    {
        var wall = new Edge(new Vector2(1, -1), new Vector2(1, 1));
        Assert.That(RayDistance(Vector2.Zero, Vector2.UnitX, wall, 5f), Is.EqualTo(1f));
        Assert.That(RayDistance(Vector2.Zero, -Vector2.UnitX, wall, 5f), Is.EqualTo(5f));
        Assert.That(RayDistance(Vector2.Zero, Vector2.UnitY, wall, 5f), Is.EqualTo(5f));
    }

    [Test]
    public void NarrowOccluderCannotFallBetweenRegularRays()
    {
        var wall = new Edge(new Vector2(1, -0.003f), new Vector2(1, 0.003f));
        var vertices = BuildMesh([wall]);
        Assert.That(Contains(vertices, new Vector2(2, 0)), Is.False);
        Assert.That(Contains(vertices, new Vector2(0.5f, 0)), Is.True);
        Assert.That(Contains(vertices, new Vector2(2, 0.1f)), Is.True);
    }

    [Test]
    public void DoorAperturePassesLightWhileDoorFrameStopsIt()
    {
        Edge[] frame =
        [
            new(new Vector2(1, -4), new Vector2(1, -0.25f)),
            new(new Vector2(1, 0.25f), new Vector2(1, 4)),
        ];
        var open = BuildMesh(frame);
        Assert.That(Contains(open, new Vector2(2, 0)), Is.True);
        Assert.That(Contains(open, new Vector2(2, 1)), Is.False);
        var closed = BuildMesh([..frame, new Edge(new Vector2(1, -0.25f), new Vector2(1, 0.25f))]);
        Assert.That(Contains(closed, new Vector2(2, 0)), Is.False);
    }

    [Test]
    public void PolygonClippingWorksAcrossTheAngleSeam()
    {
        var wall = new Edge(new Vector2(-1, -1), new Vector2(-1, 1));
        var vertices = BuildMesh([wall]);
        Assert.That(Contains(vertices, new Vector2(-2, 0)), Is.False);
        Assert.That(Contains(vertices, new Vector2(-0.5f, 0)), Is.True);
        Assert.That(Contains(vertices, new Vector2(2, 0)), Is.True);
    }

    [Test]
    public void RotatedGridGeometryRetainsItsShadow()
    {
        var matrix = Matrix3x2.CreateRotation(0.7f) * Matrix3x2.CreateTranslation(200, -130);
        var origin = Vector2.Transform(Vector2.Zero, matrix);
        var wall = new Edge(Vector2.Transform(new Vector2(1, -1), matrix),
            Vector2.Transform(new Vector2(1, 1), matrix));
        var vertices = BuildMesh([wall], origin);
        Assert.That(Contains(vertices, Vector2.Transform(new Vector2(2, 0), matrix)), Is.False);
        Assert.That(Contains(vertices, Vector2.Transform(new Vector2(0.5f, 0), matrix)), Is.True);
    }

    [Test]
    public void GeometryBudgetOverflowFailsClosed()
    {
        Edge[] walls = [new(new Vector2(1, -1), new Vector2(1, 1)), new(new Vector2(2, -1), new Vector2(2, 1))];
        var vertices = new List<Vector2>();
        Assert.That(Build(Vector2.Zero, 5f, walls, 24, 1, new List<Edge>(), new List<float>(), vertices), Is.False);
        Assert.That(vertices, Is.Empty);
    }

    [TestCase(0.005f, -1f)]
    [TestCase(-0.005f, 1f)]
    public void WallMountedDiffuseLightPointsIntoTheOpenRoom(float wallY, float expectedY)
    {
        var vertices = BuildMesh([new Edge(new Vector2(-8, wallY), new Vector2(8, wallY))]);
        var direction = SurfaceDirection(System.Runtime.InteropServices.CollectionsMarshal.AsSpan(vertices));
        Assert.That(Vector2.Dot(direction, new Vector2(0, expectedY)), Is.GreaterThan(0.99f));
    }

    [Test]
    public void UnobstructedSourceUsesTheViewDirectionFallback()
    {
        var vertices = BuildMesh([]);
        Assert.That(SurfaceDirection(System.Runtime.InteropServices.CollectionsMarshal.AsSpan(vertices)),
            Is.EqualTo(Vector2.Zero));
    }

    [TestCase(0f)]
    [TestCase(-1f)]
    [TestCase(float.NaN)]
    [TestCase(float.PositiveInfinity)]
    public void InvalidRadiusHasNoVisibilityMesh(float radius)
    {
        Assert.That(Build(Vector2.Zero, radius, [], 24, 12, new List<Edge>(), new List<float>(),
            new List<Vector2>()), Is.False);
    }

    [Test]
    public void ReactivePulseHasFiniteLifetimeAndSmoothDecay()
    {
        Assert.That(Pulse(-0.1f, 0.5f), Is.Zero);
        Assert.That(Pulse(0f, 0.5f), Is.EqualTo(1f));
        Assert.That(Pulse(0.25f, 0.5f), Is.EqualTo(0.25f));
        Assert.That(Pulse(0.5f, 0.5f), Is.Zero);
        Assert.That(Pulse(1f, 0.5f), Is.Zero);
        Assert.That(Pulse(float.NaN, 0.5f), Is.Zero);
    }

    [Test]
    public void OffscreenLampMustReachTheViewWithItsActualRadius()
    {
        var bounds = new Box2(-2f, -2f, 2f, 2f);
        Assert.That(Coverage(bounds, Vector2.Zero, 1f), Is.EqualTo(1));
        Assert.That(Coverage(bounds, new Vector2(2.8f, 2.8f), 1f), Is.Zero);
        Assert.That(Coverage(bounds, new Vector2(2.5f, 2f), 1f), Is.InRange(0.1f, 0.9f));
        Assert.That(Coverage(bounds, new Vector2(3f, 2f), 1f), Is.Zero);
        Assert.That(Coverage(bounds, Vector2.Zero, float.NaN), Is.Zero);
    }

    [Test]
    public void DistantDoorInvalidatesOnlyLightsWithinReach()
    {
        var wall = new Edge(new Vector2(1, -1), new Vector2(1, 1));
        var door = new Edge(new Vector2(3, -1), new Vector2(3, 1));
        Assert.That(CinematicOcclusionRenderer.Unchanged(Vector2.Zero, 2, [door, wall], [wall]), Is.True);
        Assert.That(CinematicOcclusionRenderer.Unchanged(Vector2.Zero, 4, [door, wall], [wall]), Is.False);
        Assert.That(CinematicOcclusionRenderer.Unchanged(Vector2.Zero, 4, [wall], [wall, door]), Is.False);
        Assert.That(CinematicOcclusionRenderer.Unchanged(Vector2.Zero, 4, [door], [wall]), Is.False);
    }

    [Test]
    public void AdaptiveBudgetIgnoresIsolatedHitchesAndWaitsForRecovery()
    {
        var budget = new CinematicLightingBudget();
        budget.Update(true, 0.6f, 40, 4);
        for (var i = 0; i < 10; i++)
            budget.Update(true, 0.04f, 6, 0);
        Assert.That(budget.Reduced, Is.False);
        for (var i = 0; i < 10; i++)
            budget.Update(true, 0.04f, 8, 4);
        Assert.That(budget.Reduced, Is.True);
        for (var i = 0; i < 90; i++)
            budget.Update(true, 0.016f, 40, 0);
        Assert.That(budget.Reduced, Is.True);
        for (var i = 0; i < 50; i++)
            budget.Update(true, 0.016f, 40, 0);
        Assert.That(budget.Reduced, Is.False);
        for (var i = 0; i < 15; i++)
            budget.Update(true, 0.03f, 20, 0);
        Assert.That(budget.Reduced, Is.True);
        budget.Update(false, 0.03f, 40, 4);
        Assert.That(budget.Reduced, Is.False);
    }

    [Test]
    public void NeutralFixturesUseKnownAreaPalettes()
    {
        var medical = CinematicLightingSystem.AreaTint("AU14AreaStableGarrisonMedbay", Color.White);
        var dorm = CinematicLightingSystem.AreaTint("CMUAreaVigilanceDorms", Color.White);
        var industry = CinematicLightingSystem.AreaTint("CMUAreaVigilanceEngineering", Color.White);
        Assert.That(medical.B, Is.GreaterThan(medical.R));
        Assert.That(dorm.B, Is.LessThan(dorm.R));
        Assert.That(industry.B, Is.LessThan(dorm.B));
        Assert.That(CinematicLightingSystem.AreaTint("Unknown", Color.White), Is.EqualTo(Color.White));
    }

    [Test]
    public void DenseShadowsCanTriggerAdaptationWithoutAFlash()
    {
        var budget = new CinematicLightingBudget();
        for (var i = 0; i < 12; i++)
            budget.Update(true, 0.032f, 4, 0, 380);
        Assert.That(budget.Reduced, Is.True);
        for (var i = 0; i < 90; i++)
            budget.Update(true, 0.032f, 4, 0, 110);
        Assert.That(budget.Reduced, Is.True);
        for (var i = 0; i < 130; i++)
            budget.Update(true, 0.016f, 4, 0, 110);
        Assert.That(budget.Reduced, Is.False);
    }

    [Test]
    public void PresetsBoundEveryExpensiveFeatureAndOffHasNoBudget()
    {
        Assert.That(CinematicLightingQuality.For(0), Is.EqualTo(default(CinematicLightingQuality)));
        Assert.That(CinematicLightingQuality.For(-100), Is.EqualTo(default(CinematicLightingQuality)));
        var low = CinematicLightingQuality.For(1);
        var medium = CinematicLightingQuality.For(2);
        var high = CinematicLightingQuality.For(3);
        var ultra = CinematicLightingQuality.For(4);
        Assert.That(low.Irradiance, Is.False);
        Assert.That(medium.Irradiance, Is.True);
        Assert.That(medium.SurfaceEffects, Is.False);
        Assert.That(medium.Sources, Is.InRange(low.Sources + 1, high.Sources - 1));
        Assert.That(low.SurfaceEffects, Is.False);
        Assert.That(low.AtmosphericSources, Is.Zero);
        Assert.That(high.SurfaceEffects, Is.True);
        Assert.That(high.Sources, Is.LessThan(ultra.Sources));
        Assert.That(high.AtmosphericSources, Is.LessThan(ultra.AtmosphericSources));
        Assert.That(high.BloomLevels, Is.LessThan(ultra.BloomLevels));
        Assert.That(high.LocalEdges, Is.LessThan(ultra.LocalEdges));
        Assert.That(CinematicLightingQuality.For(int.MaxValue), Is.EqualTo(ultra));
    }

    private static List<Vector2> BuildMesh(Edge[] edges, Vector2 origin = default)
    {
        var vertices = new List<Vector2>();
        Assert.That(Build(origin, 5f, edges, 24, 320, new List<Edge>(), new List<float>(), vertices), Is.True);
        return vertices;
    }

    private static bool Contains(List<Vector2> vertices, Vector2 point)
    {
        for (var i = 1; i < vertices.Count - 1; i++)
        {
            if (MathF.Abs(Cross(vertices[i] - vertices[0], vertices[i + 1] - vertices[0])) < 0.00000001f)
                continue;
            var a = Cross(vertices[i] - vertices[0], point - vertices[0]);
            var b = Cross(vertices[i + 1] - vertices[i], point - vertices[i]);
            var c = Cross(vertices[0] - vertices[i + 1], point - vertices[i + 1]);
            if (a >= -0.000001f && b >= -0.000001f && c >= -0.000001f)
                return true;
        }
        return false;
    }
}
