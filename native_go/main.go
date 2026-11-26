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

func main() {
	if len(os.Args) < 3 || os.Args[1] != "checar-cota" {
		fmt.Println(`{"disponivel":false,"erro":"uso: youtube_fast checar-cota <canal>"}`)
		os.Exit(1)
	}
	canal := os.Args[2]
	credPath, tokPath := resolveCredPaths(canal)

	credBytes, err := os.ReadFile(credPath)
	if err != nil {
		fmt.Printf(`{"disponivel":false,"erro":%q}`+"\n", err.Error())
		os.Exit(1)
	}
	tokBytes, err := os.ReadFile(tokPath)
	if err != nil {
		fmt.Printf(`{"disponivel":false,"erro":%q}`+"\n", err.Error())
		os.Exit(1)
	}

	var creds CredsFile
	var tok TokensFile
	if err := json.Unmarshal(credBytes, &creds); err != nil {
		fmt.Printf(`{"disponivel":false,"erro":%q}`+"\n", err.Error())
		os.Exit(1)
	}
	if err := json.Unmarshal(tokBytes, &tok); err != nil {
		fmt.Printf(`{"disponivel":false,"erro":%q}`+"\n", err.Error())
		os.Exit(1)
	}

	cfg := creds.Installed
	if cfg == nil {
		cfg = creds.Web
	}
	if cfg == nil {
		fmt.Println(`{"disponivel":false,"erro":"credenciais invalidas"}`)
		os.Exit(1)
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
		fmt.Printf(`{"disponivel":false,"erro":%q}`+"\n", err.Error())
		os.Exit(1)
	}
	defer resp.Body.Close()
	body, _ := io.ReadAll(resp.Body)
	if resp.StatusCode != 200 {
		fmt.Printf(`{"disponivel":false,"status":%d,"erro":%q}`+"\n", resp.StatusCode, string(bytes.TrimSpace(body)))
		os.Exit(1)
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
		fmt.Println(`{"disponivel":false,"erro":"canal nao encontrado"}`)
		os.Exit(1)
	}

	fmt.Printf(`{"disponivel":true,"channelId":%q,"title":%q}`+"\n", chRes.Items[0].ID, chRes.Items[0].Snippet.Title)
}
