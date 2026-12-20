package main

import (
	"archive/zip"
	"bytes"
	_ "embed"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
)

//go:embed payload.zip
var data []byte

func launch() error {
	base, err := os.UserCacheDir()
	if err != nil {
		return err
	}
	base = filepath.Join(base, "Groove")
	root := filepath.Join(base, "win64-v1")
	if _, err = os.Stat(root); os.IsNotExist(err) {
		fmt.Println("Preparing Groove for first use...")
		if err = os.MkdirAll(base, 0700); err != nil {
			return err
		}
		dir, err := os.MkdirTemp(base, "install")
		if err != nil {
			return err
		}
		defer os.RemoveAll(dir)
		z, err := zip.NewReader(bytes.NewReader(data), int64(len(data)))
		if err != nil {
			return err
		}
		for _, f := range z.File {
			if f.FileInfo().IsDir() {
				continue
			}
			path := filepath.Join(dir, f.Name)
			if err = os.MkdirAll(filepath.Dir(path), 0700); err != nil {
				return err
			}
			r, err := f.Open()
			if err != nil {
				return err
			}
			w, err := os.Create(path)
			if err != nil {
				return err
			}
			_, err = io.Copy(w, r)
			r.Close()
			closeErr := w.Close()
			if err != nil {
				return err
			}
			if closeErr != nil {
				return closeErr
			}
		}
		if err = os.Rename(dir, root); err != nil {
			return err
		}
	}
	home := filepath.Join(root, "app")
	c := exec.Command(filepath.Join(home, "python.exe"), "start.py")
	c.Dir = home
	c.Stdout = os.Stdout
	c.Stderr = os.Stderr
	c.Stdin = os.Stdin
	return c.Run()
}
func main() {
	if err := launch(); err != nil {
		fmt.Println("Groove could not start.", err, "Press Enter to exit.")
		fmt.Scanln()
	}
}
