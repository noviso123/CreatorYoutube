package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"
)

type CredsFile struct {
	Installed *OAuthCfg `json:"installed"`
	Web       *OAuthCfg `json:"web"`
}

type OAuthCfg struct {
	ClientID     string `json:"client_id"`
	ClientSecret string `json:"client_secret"`
}

type TokensFile struct {
	AccessToken  string `json:"access_token"`
	RefreshToken string `json:"refresh_token"`
	ExpiryDate   int64  `json:"expiry_date"`
}

func resolveCredPaths(canal string) (string, string) {
	credDir := filepath.Join("credentials")
	credPath := filepath.Join(credDir, "google-youtube.json")
	tokPath := filepath.Join(credDir, "youtube-tokens.json")
	if canal != "" && canal != "jhonatan-satiro" {
		pCred := filepath.Join(credDir, "channels", canal, "google-youtube-"+canal+".json")
		pTok := filepath.Join(credDir, "channels", canal, "youtube-tokens.json")
		if _, err := os.Stat(pCred); err == nil {
			credPath = pCred
		}
		if _, err := os.Stat(pTok); err == nil {
			tokPath = pTok
		}
	}
	return credPath, tokPath
}

func refreshAccessToken(cfg *OAuthCfg, tok *TokensFile) (string, error) {
	form := url.Values{}
	form.Set("client_id", cfg.ClientID)
	form.Set("client_secret", cfg.ClientSecret)
	form.Set("refresh_token", tok.RefreshToken)
	form.Set("grant_type", "refresh_token")

	client := &http.Client{Timeout: 8 * time.Second}
	resp, err := client.Post("https://oauth2.googleapis.com/token", "application/x-www-form-urlencoded", strings.NewReader(form.Encode()))
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()
	body, _ := io.ReadAll(resp.Body)
	if resp.StatusCode != 200 {
		return "", fmt.Errorf("oauth refresh %d: %s", resp.StatusCode, string(body))
	}
	var res struct {
		AccessToken string `json:"access_token"`
		ExpiresIn   int64  `json:"expires_in"`
	}
	if err := json.Unmarshal(body, &res); err != nil {
		return "", err
	}
	return res.AccessToken, nil
}

func checarCanal(canal string) (bool, string, string, string) {
	credPath, tokPath := resolveCredPaths(canal)

	credBytes, err := os.ReadFile(credPath)
	if err != nil {
		return false, "", "", err.Error()
	}
	tokBytes, err := os.ReadFile(tokPath)
	if err != nil {
		return false, "", "", err.Error()
	}

	var creds CredsFile
	var tok TokensFile
	if err := json.Unmarshal(credBytes, &creds); err != nil {
		return false, "", "", err.Error()
	}
	if err := json.Unmarshal(tokBytes, &tok); err != nil {
		return false, "", "", err.Error()
	}

	cfg := creds.Installed
	if cfg == nil {
		cfg = creds.Web
	}
	if cfg == nil {
		return false, "", "", "credenciais invalidas"
	}

	accessToken := tok.AccessToken
	if tok.RefreshToken != "" && (accessToken == "" || time.Now().UnixMilli() >= tok.ExpiryDate-60000) {
		newTok, err := refreshAccessToken(cfg, &tok)
		if err == nil && newTok != "" {
			accessToken = newTok
		}
	}

	req, _ := http.NewRequest("GET", "https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true", nil)
	req.Header.Set("Authorization", "Bearer "+accessToken)
	client := &http.Client{Timeout: 8 * time.Second}
	resp, err := client.Do(req)
	if err != nil {
		return false, "", "", err.Error()
	}
	defer resp.Body.Close()
	body, _ := io.ReadAll(resp.Body)
	if resp.StatusCode != 200 {
		return false, "", "", fmt.Sprintf("HTTP %d: %s", resp.StatusCode, string(bytes.TrimSpace(body)))
	}

	var chRes struct {
		Items []struct {
			ID      string `json:"id"`
			Snippet struct {
				Title string `json:"title"`
			} `json:"snippet"`
		} `json:"items"`
	}
	if err := json.Unmarshal(body, &chRes); err != nil || len(chRes.Items) == 0 {
		return false, "", "", "canal nao encontrado"
	}
	return true, chRes.Items[0].ID, chRes.Items[0].Snippet.Title, ""
}

func main() {
	if len(os.Args) < 2 {
		fmt.Println(`{"disponivel":false,"erro":"uso: youtube_fast <checar-cota <canal> | status-todos>"}`)
		os.Exit(1)
	}

	if os.Args[1] == "status-todos" {
		canais := []string{
			"jhonatan-satiro",
			"dossies-gta-6",
			"inside-hidden-tech",
			"geheime-verborgene-geschichte",
			"constelacao-sistemica-terapia",
		}
		var wg sync.WaitGroup
		var mu sync.Mutex
		for _, c := range canais {
			wg.Add(1)
			go func(cid string) {
				defer wg.Done()
				ok, id, title, errMsg := checarCanal(cid)
				mu.Lock()
				defer mu.Unlock()
				if ok {
					fmt.Printf(`{"canal":%q,"disponivel":true,"channelId":%q,"title":%q}`+"\n", cid, id, title)
				} else {
					fmt.Printf(`{"canal":%q,"disponivel":false,"erro":%q}`+"\n", cid, errMsg)
				}
			}(c)
		}
		wg.Wait()
		return
	}

	if len(os.Args) < 3 || os.Args[1] != "checar-cota" {
		fmt.Println(`{"disponivel":false,"erro":"uso: youtube_fast checar-cota <canal>"}`)
		os.Exit(1)
	}
	ok, id, title, errMsg := checarCanal(os.Args[2])
	if !ok {
		fmt.Printf(`{"disponivel":false,"erro":%q}`+"\n", errMsg)
		os.Exit(1)
	}
	fmt.Printf(`{"disponivel":true,"channelId":%q,"title":%q}`+"\n", id, title)
}
