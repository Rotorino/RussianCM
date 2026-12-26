using System.IO;
using Content.IntegrationTests.Fixtures;
using Content.Shared._RuCM.CommunityPolls;
using Lidgren.Network;
using Robust.Shared.Network;
using Robust.Shared.Serialization;

namespace Content.IntegrationTests._RuCM.CommunityPolls;

[TestFixture, NonParallelizable]
public sealed class CommunityPollWireTest : GameTest
{
    public override PoolSettings PoolSettings => new() { InLobby = true };

    [Test]
    public async Task MaximumFormsFitAndBackgroundTrafficStaysBounded()
    {
        await Server.WaitAssertion(() =>
        {
            var serializer = Server.ResolveDependency<IRobustSerializer>();
            int RoundTrip<T>(T message, out T copy) where T : NetMessage, new()
            {
                var packet = (NetOutgoingMessage) Activator.CreateInstance(typeof(NetOutgoingMessage), true)!;
                message.WriteToBuffer(packet, serializer);
                var input = (NetIncomingMessage) Activator.CreateInstance(typeof(NetIncomingMessage), true)!;
                input.Data = packet.Data;
                input.LengthBytes = packet.LengthBytes;
                copy = new T();
                copy.ReadFromBuffer(input, serializer);
                Assert.That(input.Position, Is.EqualTo(input.LengthBits));
                return packet.LengthBytes;
            }

            var now = DateTime.UtcNow.Ticks;
            var id = Guid.NewGuid();
            var badge = new MsgPollReply { Body = new PollReply
            {
                RequestId = id, ServerTime = now, Unanswered = 10, NextExpiry = now + TimeSpan.TicksPerDay,
            } };
            var bytes = RoundTrip(badge, out var received);
            Assert.That(received.Body.Unanswered, Is.EqualTo(10));
            Assert.That(received.Body.Cards, Is.Empty);
            Assert.That(received.Body.Detail, Is.Null);
            Assert.That(bytes, Is.LessThan(128));
            TestContext.Out.WriteLine($"Badge {bytes} bytes");

            foreach (var c in new[] { 'Я', '界' })
            {
                var title = new string(c, 100);
                var prompt = new string(c, 400);
                var cards = Enumerable.Range(1, CommunityPollRules.MaxActive).Select(i =>
                    new PollCard(Guid.NewGuid(), title, now, now + i, 100, false)).ToArray();
                var list = new MsgPollReply { Body = new PollReply { RequestId = id, ServerTime = now, Cards = cards } };
                var size = RoundTrip(list, out var page);
                Assert.That(page.Body.Cards, Is.EqualTo(cards));
                Assert.That(page.Body.Detail, Is.Null);
                Assert.That(size, Is.LessThan(4096));

                var options = Enumerable.Range(1, 12).Select(i =>
                    new CommunityPollAnswer(i, new string(c, 158) + i.ToString("00"), 100, false)).ToArray();
                var questions = Enumerable.Range(1, 12).Select(i =>
                    new PollQuestionEntry(i, prompt, PollQuestionKind.Multiple, options, null, true, 100)).ToArray();
                var form = new CommunityPollEntry(id, title, now, now + 1, 100, false, questions);
                var detail = new MsgPollReply { Body = new PollReply { RequestId = id, ServerTime = now, Detail = form } };
                var formBytes = RoundTrip(detail, out var full);
                Assert.That(full.Body.Detail!.Questions.Last().Options, Is.EqualTo(options));
                var draft = new MsgPollRequest
                {
                    Action = PollAction.Create, Title = title, Minutes = 10, OperationId = Guid.NewGuid(),
                    Questions = questions.Select(q => new PollQuestionDraft(prompt, q.Kind,
                        q.Options.Select(o => o.Text).ToArray(), false)).ToArray(),
                };
                Assert.That(RoundTrip(draft, out var created), Is.LessThan(MsgPollRequest.MaxDraftBytes));
                Assert.That(created.OperationId, Is.EqualTo(draft.OperationId));
                Assert.That(created.Questions.Last().IsRequired, Is.False);
                var text = new string(c, 2000);
                var vote = new MsgPollRequest
                {
                    Action = PollAction.Vote, PollId = id,
                    Answers = questions.Select(_ => new PollResponse([], text)).ToArray(),
                };
                Assert.That(RoundTrip(vote, out var voted), Is.LessThan(MsgPollRequest.MaxVoteBytes));
                Assert.That(voted.Answers.Last().Text, Is.EqualTo(text));
                detail.Body.Detail = form with
                {
                    Answered = true,
                    Questions = questions.Select(q => q with { Kind = PollQuestionKind.LongText, Options = [], OwnText = text }).ToArray(),
                };
                var textBytes = RoundTrip(detail, out var own);
                Assert.That(own.Body.Detail!.Questions.Last().OwnText, Is.EqualTo(text));
                TestContext.Out.WriteLine($"{c} cards {size}, choices {formBytes}, own {textBytes} bytes");
            }

            var oversized = (NetIncomingMessage) Activator.CreateInstance(typeof(NetIncomingMessage), true)!;
            oversized.Data = new byte[MsgPollRequest.MaxDraftBytes + 1];
            oversized.LengthBytes = oversized.Data.Length;
            oversized.Data[0] = (byte) PollAction.Create;
            Assert.Throws<InvalidDataException>(() => new MsgPollRequest().ReadFromBuffer(oversized, serializer));
            Assert.That(oversized.PositionInBytes, Is.EqualTo(1));
        });
    }
}
