$doc#ifdef __cplusplus
struct $name {
$fields
};
#else
typedef struct $name {
$fields
} $name;
#endif