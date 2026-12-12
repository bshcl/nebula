using System;
using System.Threading.Tasks;
using Nebula.Net;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace Nebula.Modules.Battle
{
    /// <summary>
    /// Shows the server battle snapshot and sends the player's chosen action id.
    /// Hit points and legal actions are copied from the response. This view does not
    /// decide damage or which moves are allowed.
    /// </summary>
    public class BattleHudUI : MonoBehaviour
    {
        [SerializeField] private string apiV1Root = "http://127.0.0.1:8000/api/v1";
        [SerializeField] private TextMeshProUGUI statusText;
        [SerializeField] private Button startButton;
        [SerializeField] private Button guardButton;
        [SerializeField] private Button illegalButton;

        private readonly NebulaApiService _api = new NebulaApiService();
        private string _sessionId = "";
        private string _battleId = "";
        private BattleSnapshot _lastSnapshot;

        private void Awake()
        {
            _sessionId = "unity-battle-" + DateTime.UtcNow.Ticks;
        }

        private void OnEnable()
        {
            if (startButton != null)
            {
                startButton.onClick.AddListener(OnStartClicked);
            }

            if (guardButton != null)
            {
                guardButton.onClick.AddListener(OnGuardClicked);
            }

            if (illegalButton != null)
            {
                illegalButton.onClick.AddListener(OnIllegalClicked);
            }

            RefreshButtons();
        }

        private void OnDisable()
        {
            if (startButton != null)
            {
                startButton.onClick.RemoveListener(OnStartClicked);
            }

            if (guardButton != null)
            {
                guardButton.onClick.RemoveListener(OnGuardClicked);
            }

            if (illegalButton != null)
            {
                illegalButton.onClick.RemoveListener(OnIllegalClicked);
            }
        }

        private void OnStartClicked()
        {
            _ = StartFight();
        }

        private void OnGuardClicked()
        {
            _ = SendGuard();
        }

        private void OnIllegalClicked()
        {
            _ = SendUnlistedAction();
        }

        private async Task StartFight()
        {
            BattleCallResult result = await _api.StartBattleAsync(apiV1Root, _sessionId);
            ApplyResult(result);
        }

        private async Task SendGuard()
        {
            if (string.IsNullOrEmpty(_battleId))
            {
                return;
            }

            BattleCallResult result = await _api.ActBattleAsync(apiV1Root, _battleId, "player", "guard");
            ApplyResult(result);
        }

        private async Task SendUnlistedAction()
        {
            if (string.IsNullOrEmpty(_battleId))
            {
                return;
            }

            BattleCallResult result = await _api.ActBattleAsync(apiV1Root, _battleId, "player", "strike");
            ApplyResult(result);
        }

        private void ApplyResult(BattleCallResult result)
        {
            if (result == null)
            {
                return;
            }

            if (!result.Ok)
            {
                ShowRejection(result);
                return;
            }

            if (result.Snapshot == null)
            {
                return;
            }

            _lastSnapshot = result.Snapshot;
            _battleId = result.Snapshot.BattleId;
            RenderSnapshot(result.Snapshot);
            RefreshButtons();
        }

        private void ShowRejection(BattleCallResult result)
        {
            string detail = string.IsNullOrEmpty(result.ErrorDetail)
                ? "Request rejected."
                : result.ErrorDetail;
            if (statusText != null && _lastSnapshot != null)
            {
                statusText.text = FormatSnapshot(_lastSnapshot) + "\n" + detail;
            }
            else if (statusText != null)
            {
                statusText.text = detail;
            }

            RefreshButtons();
        }

        private void RenderSnapshot(BattleSnapshot snapshot)
        {
            if (statusText != null)
            {
                statusText.text = FormatSnapshot(snapshot);
            }
        }

        private static string FormatSnapshot(BattleSnapshot snapshot)
        {
            string player = FormatUnit(snapshot, "player");
            string sakura = FormatUnit(snapshot, "sakura");
            string enemy = FormatUnit(snapshot, "enemy_01");
            string outcome = string.IsNullOrEmpty(snapshot.Outcome) ? "ongoing" : snapshot.Outcome;
            return $"phase {snapshot.Phase}  round {snapshot.Round}  {outcome}\n{player}\n{sakura}\n{enemy}";
        }

        private static string FormatUnit(BattleSnapshot snapshot, string unitId)
        {
            if (snapshot.Units == null)
            {
                return unitId + " (missing)";
            }

            foreach (BattleUnitDto unit in snapshot.Units)
            {
                if (unit != null && unit.Id == unitId)
                {
                    return $"{unit.Id}  {unit.Hp}/{unit.HpMax}";
                }
            }

            return unitId + " (missing)";
        }

        private void RefreshButtons()
        {
            bool fighting = _lastSnapshot != null && string.IsNullOrEmpty(_lastSnapshot.Outcome);
            if (guardButton != null)
            {
                guardButton.interactable = fighting && ServerListsGuard();
            }

            if (illegalButton != null)
            {
                illegalButton.interactable = fighting;
            }
        }

        private bool ServerListsGuard()
        {
            if (_lastSnapshot?.LegalActions == null)
            {
                return false;
            }

            if (!_lastSnapshot.LegalActions.TryGetValue("player", out string[] actions) || actions == null)
            {
                return false;
            }

            foreach (string action in actions)
            {
                if (action == "guard")
                {
                    return true;
                }
            }

            return false;
        }

        /// <summary>Play-mode hook so a check can press the same path a button uses.</summary>
        public Task PressStartForTest()
        {
            return StartFight();
        }

        public Task PressGuardForTest()
        {
            return SendGuard();
        }

        public Task PressIllegalForTest()
        {
            return SendUnlistedAction();
        }

        public string StatusForTest => statusText != null ? statusText.text : "";
    }
}
