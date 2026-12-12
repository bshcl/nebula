using System;
using System.Collections.Generic;
using Newtonsoft.Json;

namespace Nebula.Net
{
    [Serializable]
    public class BattleEnvelope
    {
        [JsonProperty("status")]
        public string Status;

        [JsonProperty("data")]
        public BattleSnapshot Data;
    }

    [Serializable]
    public class BattleSnapshot
    {
        [JsonProperty("battle_id")]
        public string BattleId;

        [JsonProperty("phase")]
        public string Phase;

        [JsonProperty("round")]
        public int Round;

        [JsonProperty("outcome")]
        public string Outcome;

        [JsonProperty("units")]
        public BattleUnitDto[] Units;

        [JsonProperty("legal_actions")]
        public Dictionary<string, string[]> LegalActions;
    }

    [Serializable]
    public class BattleUnitDto
    {
        [JsonProperty("id")]
        public string Id;

        [JsonProperty("hp")]
        public int Hp;

        [JsonProperty("hp_max")]
        public int HpMax;
    }

    public class BattleCallResult
    {
        public bool Ok;
        public long StatusCode;
        public string ErrorDetail;
        public BattleSnapshot Snapshot;
    }
}
