using System.IO;
using System.Text;
using Lidgren.Network;
using Robust.Shared.Network;
using Robust.Shared.Serialization;
using static Content.Shared._RuCM.CommunityPolls.CommunityPollRules;

namespace Content.Shared._RuCM.CommunityPolls;

// Use directed NetMessages in both directions. Entity events are automatically copied to client replays.
public sealed class MsgPollRequest : NetMessage
{
    public override MsgGroups MsgGroup => MsgGroups.Command;
    public Guid RequestId = Guid.NewGuid();
    public PollAction Action;
    public int? ArchivePage;
    public Guid KnownVersion;
    public Guid PollId;
    public int QuestionId;
    public int TextPage;
    public Guid OperationId;
    public string Title = "";
    public int Minutes;
    public PollQuestionDraft[] Questions = [];
    public PollResponse[] Answers = [];

    // Even a full draft with three UTF-8 bytes per UTF-16 code unit fits these bounds.
    public const int MaxDraftBytes = 84 * 1024;
    public const int MaxVoteBytes = 72 * 1024;

    public override void ReadFromBuffer(NetIncomingMessage buffer, IRobustSerializer serializer)
    {
        var bytes = buffer.LengthBytes - buffer.PositionInBytes;
        buffer.AssertAtLeastSize(17);
        Action = (PollAction) buffer.ReadByte();
        var limit = Action switch
        {
            PollAction.Create => MaxDraftBytes,
            PollAction.Vote => MaxVoteBytes,
            PollAction.ReadText => 57,
            _ => 48,
        };
        if (bytes > limit)
            throw new InvalidDataException("Poll request too large");

        RequestId = buffer.ReadGuid();
        switch (Action)
        {
            case PollAction.Badge:
                break;
            case PollAction.List:
            case PollAction.AdminList:
                buffer.AssertAtLeastSize(4);
                var page = buffer.ReadInt32();
                ArchivePage = page == -1 ? null : page;
                KnownVersion = buffer.ReadGuid();
                break;
            case PollAction.Detail:
            case PollAction.AdminDetail:
            case PollAction.Close:
                PollId = buffer.ReadGuid();
                break;
            case PollAction.ReadText:
                PollId = buffer.ReadGuid();
                KnownVersion = buffer.ReadGuid();
                buffer.AssertAtLeastSize(8);
                QuestionId = buffer.ReadInt32();
                TextPage = buffer.ReadInt32();
                break;
            case PollAction.Create:
                OperationId = buffer.ReadGuid();
                buffer.AssertAtLeastSize(4);
                Minutes = buffer.ReadInt32();
                Title = ReadText(buffer, TitleLength);
                Questions = new PollQuestionDraft[ReadCount(buffer, MaxQuestions)];
                for (var i = 0; i < Questions.Length; i++)
                {
                    var prompt = ReadText(buffer, PromptLength);
                    var kind = (PollQuestionKind) ReadCount(buffer, (int) PollQuestionKind.LongText);
                    var required = ReadCount(buffer, 1) == 1;
                    var options = new string[ReadCount(buffer, MaxOptions)];
                    for (var j = 0; j < options.Length; j++)
                        options[j] = ReadText(buffer, OptionLength);
                    Questions[i] = new PollQuestionDraft(prompt, kind, options, required);
                }
                break;
            case PollAction.Vote:
                PollId = buffer.ReadGuid();
                Answers = new PollResponse[ReadCount(buffer, MaxQuestions)];
                for (var i = 0; i < Answers.Length; i++)
                {
                    var options = new int[ReadCount(buffer, MaxOptions)];
                    for (var j = 0; j < options.Length; j++)
                        options[j] = ReadCount(buffer, MaxOptions);
                    Answers[i] = new PollResponse(options, ReadText(buffer, PollQuestionKind.LongText.TextLimit()));
                }
                break;
            default:
                throw new InvalidDataException("Unknown poll action");
        }

        if (buffer.Position != buffer.LengthBits)
            throw new InvalidDataException("Unexpected poll data");
    }

    private static int ReadCount(NetIncomingMessage buffer, int max)
    {
        buffer.AssertAtLeastSize(1);
        var count = buffer.ReadByte();
        return count <= max ? count : throw new InvalidDataException("Invalid poll count");
    }

    private static string ReadText(NetIncomingMessage buffer, int max)
    {
        buffer.AssertAtLeastSize(2);
        var length = buffer.ReadUInt16();
        if (length > 3 * max)
            throw new InvalidDataException("Poll field too large");
        buffer.AssertAtLeastSize(length);
        var value = Encoding.UTF8.GetString(buffer.ReadBytes(length));
        return value.Length <= max ? value : throw new InvalidDataException("Poll field too long");
    }

    private static void WriteText(NetOutgoingMessage buffer, string value)
    {
        var bytes = Encoding.UTF8.GetBytes(value);
        if (bytes.Length > ushort.MaxValue)
            throw new InvalidDataException("Poll field too large");
        buffer.Write((ushort) bytes.Length);
        buffer.Write(bytes);
    }

    public override void WriteToBuffer(NetOutgoingMessage buffer, IRobustSerializer serializer)
    {
        buffer.Write((byte) Action);
        buffer.Write(RequestId);
        switch (Action)
        {
            case PollAction.List:
            case PollAction.AdminList:
                buffer.Write(ArchivePage ?? -1);
                buffer.Write(KnownVersion);
                break;
            case PollAction.Detail:
            case PollAction.AdminDetail:
            case PollAction.Close:
                buffer.Write(PollId);
                break;
            case PollAction.ReadText:
                buffer.Write(PollId);
                buffer.Write(KnownVersion);
                buffer.Write(QuestionId);
                buffer.Write(TextPage);
                break;
            case PollAction.Create:
                buffer.Write(OperationId);
                buffer.Write(Minutes);
                WriteText(buffer, Title);
                buffer.Write((byte) Questions.Length);
                foreach (var q in Questions)
                {
                    WriteText(buffer, q.Prompt);
                    buffer.Write((byte) q.Kind);
                    buffer.Write((byte) (q.IsRequired ? 1 : 0));
                    buffer.Write((byte) q.Options.Length);
                    foreach (var option in q.Options)
                        WriteText(buffer, option);
                }
                break;
            case PollAction.Vote:
                buffer.Write(PollId);
                buffer.Write((byte) Answers.Length);
                foreach (var a in Answers)
                {
                    buffer.Write((byte) a.Options.Length);
                    foreach (var option in a.Options)
                        buffer.Write((byte) option);
                    WriteText(buffer, a.Text);
                }
                break;
        }
    }
}

public sealed class MsgPollReply : NetMessage
{
    public const int MaxBytes = 96 * 1024;
    public override MsgGroups MsgGroup => MsgGroups.Command;
    public PollReply Body = new();

    public override void ReadFromBuffer(NetIncomingMessage buffer, IRobustSerializer serializer)
    {
        var size = buffer.LengthBytes - buffer.PositionInBytes;
        if (size is <= 0 or > MaxBytes)
            throw new InvalidDataException("Invalid poll reply size");
        using var stream = new MemoryStream(size);
        buffer.ReadAlignedMemory(stream, size);
        serializer.DeserializeDirect(stream, out Body);
    }

    public override void WriteToBuffer(NetOutgoingMessage buffer, IRobustSerializer serializer)
    {
        using var stream = new MemoryStream();
        serializer.SerializeDirect(stream, Body);
        if (stream.Length > MaxBytes)
        {
            stream.SetLength(0);
            serializer.SerializeDirect(stream, new PollReply
            {
                RequestId = Body.RequestId,
                ServerTime = Body.ServerTime,
                Status = CommunityPollStatus.Unavailable,
            });
        }
        buffer.Write(stream.GetBuffer().AsSpan(0, (int) stream.Length));
    }
}
