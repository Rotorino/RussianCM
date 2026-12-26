using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DShowcaseBayTest : GameTest
{
    [TestCase(90)]
    [TestCase(270)]
    public async Task SecurityDisplayClearsDirectionalSill(int degrees)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn("ShowcaseRobot", MapCoordinates.Nullspace);
            var window = CEntMan.Spawn("CMWindowReinforcedDirectional", MapCoordinates.Nullspace);
            try
            {
                var robot = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapShowcaseRobot");
                var glass = CProtoMan.Index<CMU3DModelPrototype>("CMU3DDirectionalReinforcedWindow");
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var windowSprite = CEntMan.GetComponent<SpriteComponent>(window);
                var transforms = Client.System<SharedTransformSystem>();
                transforms.SetLocalRotation(window, Angle.FromDegrees(degrees));
                var yaw = CMU3DSceneLayout.RenderYaw(glass, (float)transforms.GetWorldRotation(window).Theta,
                    windowSprite.NoRotation, windowSprite.SnapCardinals);
                var extent = MathF.Sign(MathF.Sin(yaw));
                Assert.That(MathF.Abs(MathF.Sin(yaw)), Is.EqualTo(1f).Within(.00001f));
                Assert.That(Client.System<CMU3DLiveSceneSystem>().TrySpriteParts(sprite,robot,out var parts,out _), Is.True);
                var edge = parts.Max(p => MathF.Max(extent*p.Min.X,extent*p.Max.X));
                var windowEdge = glass.Parts.Min(p => -p.Max.Y);
                Assert.That(windowEdge-edge, Is.EqualTo(.005f).Within(.00001f));
            }
            finally
            {
                CEntMan.DeleteEntity(window);
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}
