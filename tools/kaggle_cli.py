#!/usr/bin/env python3
"""Kaggle CLI をこのクラウド環境から使うための薄い包み。

この環境は www.kaggle.com/api/v1 だけが許可され、認証（Bearer）はプロキシが
差し込む。kaggle CLI 2.x は既定で api.kaggle.com に繋ぎ、起動時にトークンを
本文で検査（introspect）するため、そのままでは動かない。ここで
  - 接続先を https://www.kaggle.com/api に差し替え（/v1/<service>/<rpc> が付く）
  - introspect を省き、ユーザー名は KAGGLE_USERNAME（既定 kb1616）
にしてから CLI を呼ぶ。本物のトークンはこの環境に置かない（ダミー値を渡す）。

使い方: python tools/kaggle_cli.py kernels list --mine
       （認証の案内文が出るが、結果は正しく返る）
"""
import os
import sys

import kagglesdk.kaggle_env as _env

_env._env_to_endpoint[_env.KaggleEnv.PROD] = "https://www.kaggle.com/api"
os.environ.setdefault("KAGGLE_API_TOKEN", "dummy_token_replaced_by_proxy")

from kaggle.api.kaggle_api_extended import KaggleApi  # noqa: E402

KaggleApi._introspect_token = lambda self, t: os.environ.get("KAGGLE_USERNAME", "kb1616")
sys.argv[0] = "kaggle"

from kaggle.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
