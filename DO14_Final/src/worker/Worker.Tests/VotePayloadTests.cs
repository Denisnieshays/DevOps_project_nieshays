using Newtonsoft.Json;
using Xunit;

namespace Worker.Tests
{
    public class VotePayloadTests
    {
        [Fact]
        public void DeserializesTheVotePayloadProducedByTheVoteService()
        {
            var definition = new { vote = "", voter_id = "" };
            string json = "{\"voter_id\":\"abc123\",\"vote\":\"a\"}";

            var result = JsonConvert.DeserializeAnonymousType(json, definition);

            Assert.Equal("abc123", result.voter_id);
            Assert.Equal("a", result.vote);
        }

        [Fact]
        public void IgnoresExtraFieldsInThePayload()
        {
            var definition = new { vote = "", voter_id = "" };
            string json = "{\"voter_id\":\"abc123\",\"vote\":\"b\",\"timestamp\":12345}";

            var result = JsonConvert.DeserializeAnonymousType(json, definition);

            Assert.Equal("abc123", result.voter_id);
            Assert.Equal("b", result.vote);
        }

        [Fact]
        public void ThrowsOnMalformedJson()
        {
            var definition = new { vote = "", voter_id = "" };
            string json = "not-json";

            Assert.ThrowsAny<JsonException>(() => JsonConvert.DeserializeAnonymousType(json, definition));
        }
    }
}
