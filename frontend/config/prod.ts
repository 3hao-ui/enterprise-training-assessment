import type { UserConfigExport } from '@tarojs/cli'

const PROD_API_BASE_URL =
  process.env.TARO_APP_API_BASE_URL || 'http://47.120.34.207:8080/api/v1'

export default {
  defineConstants: {
    API_BASE_URL: JSON.stringify(PROD_API_BASE_URL),
  },
  mini: {},
  h5: {},
} satisfies UserConfigExport<'webpack5'>
