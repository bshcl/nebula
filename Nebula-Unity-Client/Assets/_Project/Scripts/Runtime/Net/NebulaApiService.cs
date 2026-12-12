using System;
using System.Collections.Generic;
using System.Text;
using System.Threading.Tasks;
using Nebula.Core;
using Newtonsoft.Json;
using UnityEngine;
using UnityEngine.Networking;

namespace Nebula.Net
{
    public class NebulaApiService : INebulaApiService
    {
        private const string DefaultApiUrl = "http://127.0.0.1:8000/api/v1/completions";

        public async Task PostChatAsync(string apiUrl, ChatRequest request, Action<string> onChunkReceived)
        {
            string url = string.IsNullOrWhiteSpace(apiUrl) ? DefaultApiUrl : apiUrl;
            string json = JsonConvert.SerializeObject(request);
            byte[] bodyRaw = Encoding.UTF8.GetBytes(json);

            using var req = new UnityWebRequest(url, NebulaConstants.RestfulConstants.POST);
            var streamHandler = new NebulaStreamHandler();
            streamHandler.OnChunkReceived += chunk => onChunkReceived?.Invoke(chunk);

            req.uploadHandler = new UploadHandlerRaw(bodyRaw);
            req.downloadHandler = streamHandler;
            req.SetRequestHeader(
                NebulaConstants.RestfulConstants.CONTENT_TYPE,
                NebulaConstants.RestfulConstants.APPLICATION_JSON);

            var operation = req.SendWebRequest();

            while (!operation.isDone)
            {
                await Task.Yield();
            }

            if (req.result != UnityWebRequest.Result.Success)
            {
                throw new Exception($"Stream request failed: {req.error}");
            }
        }

        public async Task<InventoryResponse> GetInventoryAsync(string apiUrl, string sessionId)
        {
            // apiUrl example: http://localhost:8000/api/v1
            string url = $"{apiUrl.TrimEnd('/')}/inventory/{sessionId}";
            using var req = UnityWebRequest.Get(url);
            var op = req.SendWebRequest();
            while (!op.isDone) await Task.Yield();

            if (req.result != UnityWebRequest.Result.Success)
            {
                throw new Exception($"Inventory request failed: {req.error}");
            }
            return JsonConvert.DeserializeObject<InventoryResponse>(req.downloadHandler.text);
        }



        public async Task<QuestStatusResponse> GetQuestStatusAsync(string apiUrl, string sessionId, string questId)
        {
            string url = $"{apiUrl.TrimEnd('/')}/quests/{sessionId}/{questId}";
            using var req = UnityWebRequest.Get(url);
            var op = req.SendWebRequest();
            while (!op.isDone) await Task.Yield();

            if (req.result != UnityWebRequest.Result.Success)
                throw new Exception($"Get quest status failed: {req.responseCode} {req.downloadHandler.text}");
            return JsonConvert.DeserializeObject<QuestStatusResponse>(req.downloadHandler.text);
        }

        public async Task<QuestClaimResponse> ClaimQuestAsync(string apiUrl, string sessionId, string questId)
        {
            string url = $"{apiUrl.TrimEnd('/')}/quests/{sessionId}/{questId}/claim";
            using var req = new UnityWebRequest(url, NebulaConstants.RestfulConstants.POST);
            req.downloadHandler = new DownloadHandlerBuffer();
            req.SetRequestHeader(
                NebulaConstants.RestfulConstants.CONTENT_TYPE,
                NebulaConstants.RestfulConstants.APPLICATION_JSON);

            req.uploadHandler = new UploadHandlerRaw(Array.Empty<byte>());
            var op = req.SendWebRequest();
            while (!op.isDone) await Task.Yield();

            if (req.result != UnityWebRequest.Result.Success)
                throw new Exception($"Claim failed: {req.responseCode} {req.downloadHandler.text}");
            return JsonConvert.DeserializeObject<QuestClaimResponse>(req.downloadHandler.text);
        }

        public async Task<QuestStatusResponse> MarkQuestReadyAsync(string apiUrl, string sessionId, string questId)
        {
            string url = $"{apiUrl.TrimEnd('/')}/quests/{sessionId}/{questId}/ready";
            using var req = new UnityWebRequest(url, NebulaConstants.RestfulConstants.POST);
            req.downloadHandler = new DownloadHandlerBuffer();
            req.SetRequestHeader(
                NebulaConstants.RestfulConstants.CONTENT_TYPE,
                NebulaConstants.RestfulConstants.APPLICATION_JSON);
            req.uploadHandler = new UploadHandlerRaw(Array.Empty<byte>());
            var op = req.SendWebRequest();
            while (!op.isDone) await Task.Yield();

            if (req.result != UnityWebRequest.Result.Success)
                throw new Exception($"Mark quest ready failed: {req.responseCode} {req.downloadHandler.text}");
            return JsonConvert.DeserializeObject<QuestStatusResponse>(req.downloadHandler.text);
        }

        public Task<BattleCallResult> StartBattleAsync(string apiV1Root, string sessionId)
        {
            string url = $"{apiV1Root.TrimEnd('/')}/battle/start";
            string json = JsonConvert.SerializeObject(new { session_id = sessionId });
            return PostBattleAsync(url, json);
        }

        public Task<BattleCallResult> ActBattleAsync(
            string apiV1Root,
            string battleId,
            string actorId,
            string actionId)
        {
            string url = $"{apiV1Root.TrimEnd('/')}/battle/{battleId}/act";
            string json = JsonConvert.SerializeObject(new
            {
                actor_id = actorId,
                action_id = actionId,
                order_text = ""
            });
            return PostBattleAsync(url, json);
        }

        private static async Task<BattleCallResult> PostBattleAsync(string url, string json)
        {
            byte[] body = Encoding.UTF8.GetBytes(json);
            using var req = new UnityWebRequest(url, NebulaConstants.RestfulConstants.POST);
            req.uploadHandler = new UploadHandlerRaw(body);
            req.downloadHandler = new DownloadHandlerBuffer();
            req.SetRequestHeader(
                NebulaConstants.RestfulConstants.CONTENT_TYPE,
                NebulaConstants.RestfulConstants.APPLICATION_JSON);

            var operation = req.SendWebRequest();
            while (!operation.isDone)
            {
                await Task.Yield();
            }

            var result = new BattleCallResult
            {
                StatusCode = req.responseCode,
                Ok = req.result == UnityWebRequest.Result.Success
            };

            if (result.Ok)
            {
                var envelope = JsonConvert.DeserializeObject<BattleEnvelope>(req.downloadHandler.text);
                result.Snapshot = envelope != null ? envelope.Data : null;
                return result;
            }

            result.ErrorDetail = ReadErrorDetail(req.downloadHandler.text);
            if (string.IsNullOrEmpty(result.ErrorDetail))
            {
                result.ErrorDetail = req.error;
            }

            return result;
        }

        private static string ReadErrorDetail(string body)
        {
            if (string.IsNullOrEmpty(body))
            {
                return "";
            }

            try
            {
                var parsed = JsonConvert.DeserializeObject<Dictionary<string, object>>(body);
                if (parsed != null && parsed.TryGetValue("detail", out object detail) && detail != null)
                {
                    return detail.ToString();
                }
            }
            catch (Exception)
            {
                return body;
            }

            return body;
        }
    }
}
