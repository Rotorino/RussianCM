using System.Linq;
using System.Numerics;
using Content.Client.CMU14.Interface;
using Content.Client.CMU14.UserInterface;
using Content.Client.Voting;
using Content.Client.Voting.UI;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CCVar;
using Robust.Client.UserInterface.Controls;
using Robust.Shared.Maths;
using Robust.Shared.Timing;

namespace Content.IntegrationTests.CMU14.Lobby;

[TestFixture, NonParallelizable]
public sealed class CmuLobbyBallotTest : GameTest
{
    // The local CRT preference changes the client stylesheet shared with other lobby tests.
    public override PoolSettings PoolSettings => new() { InLobby = true, Dirty = true };

    [TestCase(5, 480, false)]
    [TestCase(12, 220, true)]
    public async Task LastChoiceFitsInsideTheBallotOrCanBeScrolledIntoView(int count, int height, bool needsScroll)
    {
        await Client.WaitAssertion(() =>
        {
            var host = new BoxContainer { Orientation = BoxContainer.LayoutOrientation.Vertical };
            var crt = Client.CfgMan.GetCVar(CCVars.CrtUiEnabled);
            try
            {
                Client.CfgMan.SetCVar(CCVars.CrtUiEnabled, true);
                var now = Client.ResolveDependency<IGameTiming>().RealTime;
                var popup = new VotePopup(new VoteManager.ActiveVote(21)
                {
                    Title = "Следующий режим игры",
                    Initiator = "Сервер",
                    StartTime = now,
                    EndTime = now + TimeSpan.FromMinutes(1),
                    Entries = Enumerable.Range(1, count)
                        .Select(i => new VoteManager.VoteEntry($"Вариант {i}")).ToArray(),
                });
                host.AddChild(popup);
                var size = new Vector2(278, height);
                VotePopup.FitInLobby(host, true, size.X, size.Y);
                var options = popup.FindControl<GridContainer>("VoteOptionsContainer");
                var last = options.Children.OfType<Button>().Last();
                var scroll = (ScrollContainer) options.Parent!.Parent!;
                var area = UIBox2.FromDimensions(Vector2.Zero, size);
                host.Measure(size);
                host.Arrange(area);

                var initialTop = last.GlobalPixelPosition.Y;
                scroll.SetScrollValue(new Vector2(0, options.Height));
                // The detached host has no UI frame loop. Scrolling only invalidates the viewport.
                scroll.Arrange(UIBox2.FromDimensions(scroll.Position, scroll.Size));
                Assert.That(last.PixelHeight, Is.Positive);
                Assert.That(last.GlobalPixelPosition.Y, Is.GreaterThanOrEqualTo(scroll.GlobalPixelPosition.Y));
                Assert.That(last.GlobalPixelPosition.Y + last.PixelHeight,
                    Is.LessThanOrEqualTo(scroll.GlobalPixelPosition.Y + scroll.PixelHeight));
                Assert.That(last.GlobalPixelPosition.Y < initialTop, Is.EqualTo(needsScroll));
            }
            finally
            {
                host.Release();
                Client.CfgMan.SetCVar(CCVars.CrtUiEnabled, crt);
            }
        });
    }

    [Test]
    public async Task CompactBallotRespectsVisibilityDeadlineAndOriginalControls()
    {
        await Client.WaitAssertion(() =>
        {
            var crt = Client.CfgMan.GetCVar(CCVars.CrtUiEnabled);
            var host = new BoxContainer { Orientation = BoxContainer.LayoutOrientation.Vertical };
            try
            {
                Client.CfgMan.SetCVar(CCVars.CrtUiEnabled, true);
                var now = Client.ResolveDependency<IGameTiming>().RealTime;
                var vote = new VoteManager.ActiveVote(17)
                {
                    Title = "Route [A]",
                    Initiator = "Command",
                    StartTime = now,
                    EndTime = now + TimeSpan.FromMinutes(3),
                    Entries =
                    [
                        new VoteManager.VoteEntry("Alpha") { Votes = 7 },
                        new VoteManager.VoteEntry("Beta") { Votes = 3 },
                    ],
                };
                var popup = new VotePopup(vote);
                host.AddChild(popup);
                popup.UpdateData();
                var options = popup.FindControl<GridContainer>("VoteOptionsContainer");
                var first = options.Children.OfType<Button>().First();
                var originalWidth = first.MinWidth;
                VotePopup.FitInLobby(host, true, 278, 188);

                Assert.That(options.Columns, Is.EqualTo(1));
                Assert.That(first.MinWidth, Is.Zero);
                Assert.That(first.Label.Visible, Is.False);
                Assert.That(first.ToolTip, Does.Not.Contain("7"));
                Assert.That(((CmuVoteBarStyleBox) first.StyleBoxOverride!).Fraction, Is.Zero);
                Assert.That(first.Children.OfType<Label>().Any(c => c.Visible && c.Text == "7"), Is.False);

                vote.DisplayVotes = true;
                vote.OurVote = 0;
                popup.UpdateData();
                var bar = (CmuVoteBarStyleBox) first.StyleBoxOverride!;
                Assert.That(bar.Fraction, Is.EqualTo(0.7f).Within(0.001f));
                Assert.That(bar.IsOurVote, Is.True);
                Assert.That(first.Children.OfType<Label>().Any(c => c.Visible && c.Text == "7"), Is.True);

                vote.DisplayVotes = false;
                vote.EndTime = now;
                popup.UpdateData();
                Assert.That(first.Disabled, Is.True);
                Assert.That(((CmuVoteBarStyleBox) first.StyleBoxOverride!).Fraction, Is.Zero);
                vote.EndTime = now + TimeSpan.FromMinutes(1);
                popup.UpdateData();
                Assert.That(first.Disabled, Is.False);

                VotePopup.FitInLobby(host, false, 278, 188);
                Assert.That(options.Children.OfType<Button>().First(), Is.SameAs(first));
                Assert.That(first.Label.Visible, Is.True);
                Assert.That(first.MinWidth, Is.EqualTo(originalWidth));
                Assert.That(first.Pressed, Is.True);
            }
            finally
            {
                host.Release();
                Client.CfgMan.SetCVar(CCVars.CrtUiEnabled, crt);
            }
        });
    }
}
