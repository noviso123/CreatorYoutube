//go:build windows

package main

import (
	"os"
	"os/exec"
	"path/filepath"
	"syscall"
)

const createNoWindow = 0x08000000

func runHidden(name string, args ...string) {
	cmd := exec.Command(name, args...)
	cmd.SysProcAttr = &syscall.SysProcAttr{
		HideWindow:    true,
		CreationFlags: createNoWindow,
	}
	_ = cmd.Start()
}

func runHiddenWait(name string, args ...string) {
	cmd := exec.Command(name, args...)
	cmd.SysProcAttr = &syscall.SysProcAttr{
		HideWindow:    true,
		CreationFlags: createNoWindow,
	}
	_ = cmd.Run()
}

func main() {
	exePath, _ := os.Executable()
	if exePath != "" {
		_ = os.Chdir(filepath.Dir(filepath.Dir(exePath)))
	}

	acao := "abrir"
	if len(os.Args) > 1 {
		acao = os.Args[1]
	}

	switch acao {
	case "abrir":
		runHidden("pythonw", "-m", "robots.app_gui")
	case "conectar":
		runHidden("node", "conectar_youtube.js")
	case "liberar":
		for _, proc := range []string{"python.exe", "pythonw.exe", "ffmpeg.exe", "node.exe"} {
			runHiddenWait("taskkill", "/F", "/IM", proc, "/T")
		}
	}
}
